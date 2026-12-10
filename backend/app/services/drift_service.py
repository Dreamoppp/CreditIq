from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, f1_score, precision_score, recall_score, roc_auc_score
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.middleware.metrics_middleware import DRIFT_OVERALL_PSI_GAUGE, DRIFT_PREDICTION_PSI_GAUGE
from app.models.assessment import Assessment, PredictionResult
from app.models.governance import ApplicationSetting
from app.models.ml import DriftReport
from app.services.model_registry_service import get_active_model_record
from ml.features.contract import RAW_FEATURES
from ml.monitoring.drift import evaluate_drift


def _get_drift_thresholds(db: Session) -> tuple[float, float]:
    row = db.scalar(select(ApplicationSetting).where(ApplicationSetting.key == "drift_thresholds"))
    if row and isinstance(row.value_json, dict):
        return float(row.value_json.get("psi_warning", 0.10)), float(row.value_json.get("psi_critical", 0.25))
    return 0.10, 0.25


def compute_and_store_drift(db: Session, window_days: int = 30, persist: bool = True) -> dict[str, Any]:
    settings = get_settings()
    mv = get_active_model_record(db)
    psi_warn, psi_crit = _get_drift_thresholds(db)

    baseline_path = settings.artifacts_path / "drift_reference_baseline.csv"
    if not baseline_path.exists():
        return {
            "id": None,
            "model_name": mv.model_name,
            "model_version": mv.version,
            "reference_window": "Training Baseline (Unavailable)",
            "evaluation_window": f"Last {window_days} days",
            "sample_size": 0,
            "overall_psi": 0.0,
            "prediction_psi": 0.0,
            "missing_feature_rate": 0.0,
            "alert_triggered": False,
            "alert_level": "none",
            "real_world_metrics_available": False,
            "real_world_metrics": None,
            "real_world_status_message": "Reference baseline file unavailable until training pipeline completes.",
            "features": [],
            "created_at": datetime.now(timezone.utc),
        }

    ref_df = pd.read_csv(baseline_path)
    ref_probs = ref_df["baseline_default_probability"].to_numpy(dtype=float)

    cutoff = datetime.now(timezone.utc) - timedelta(days=window_days)
    assessments = list(
        db.scalars(
            select(Assessment)
            .join(Assessment.prediction)
            .options(joinedload(Assessment.applicant), joinedload(Assessment.prediction))
            .where(Assessment.created_at >= cutoff)
            .order_by(Assessment.created_at.desc())
        )
        .unique()
        .all()
    )

    # Check real-world outcome availability strictly
    labeled = [a for a in assessments if a.observed_default_label is not None and a.prediction is not None]
    real_world_available = False
    real_world_metrics = None
    real_world_msg = (
        "Real-world model performance unavailable: verified post-origination default outcomes "
        f"({len(labeled)}/20 minimum) are not yet recorded."
    )
    if len(labeled) >= 20:
        y_true = np.array([int(a.observed_default_label) for a in labeled])
        y_prob = np.array([float(a.prediction.default_probability) for a in labeled])
        if len(set(y_true.tolist())) == 2:
            y_pred = (y_prob >= 0.5).astype(int)
            real_world_available = True
            real_world_metrics = {
                "labeled_count": len(labeled),
                "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
                "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
                "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
                "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
                "brier_score": round(float(brier_score_loss(y_true, y_prob)), 4),
            }
            real_world_msg = f"Computed from {len(labeled)} assessments with verified observed outcomes."

    if len(assessments) < 5:
        return {
            "id": None,
            "model_name": mv.model_name,
            "model_version": mv.version,
            "reference_window": "Training Reference (n=1000)",
            "evaluation_window": f"Last {window_days} days",
            "sample_size": len(assessments),
            "overall_psi": 0.0,
            "prediction_psi": 0.0,
            "missing_feature_rate": 0.0,
            "alert_triggered": False,
            "alert_level": "none",
            "real_world_metrics_available": real_world_available,
            "real_world_metrics": real_world_metrics,
            "real_world_status_message": (
                f"At least 5 scored assessments are required to compute reliable PSI drift (currently {len(assessments)}). "
                + real_world_msg
            ),
            "features": [],
            "created_at": datetime.now(timezone.utc),
        }

    cur_rows = []
    cur_probs = []
    for a in assessments:
        if a.applicant is None or a.prediction is None:
            continue
        cur_rows.append({col: getattr(a.applicant, col) for col in RAW_FEATURES})
        cur_probs.append(float(a.prediction.default_probability))

    cur_df = pd.DataFrame(cur_rows)
    cur_probs_arr = np.array(cur_probs, dtype=float)
    drift_res = evaluate_drift(
        ref_df,
        cur_df,
        ref_probs,
        cur_probs_arr,
        psi_warning=psi_warn,
        psi_critical=psi_crit,
    )

    DRIFT_OVERALL_PSI_GAUGE.set(drift_res["overall_psi"])
    DRIFT_PREDICTION_PSI_GAUGE.set(drift_res["prediction_psi"])

    report_id = None
    created_at = datetime.now(timezone.utc)
    if persist:
        report = DriftReport(
            model_version_id=mv.id,
            reference_window="Training Reference (n=1000)",
            evaluation_window=f"Last {window_days} days (n={len(cur_df)})",
            sample_size=len(cur_df),
            overall_psi=drift_res["overall_psi"],
            prediction_psi=drift_res["prediction_psi"],
            missing_feature_rate=drift_res["missing_feature_rate"],
            feature_drift_json={"features": drift_res["features"]},
            alert_triggered=drift_res["alert_triggered"],
            alert_level=drift_res["alert_level"],
            real_world_metrics_available=real_world_available,
            real_world_metrics_json=real_world_metrics,
        )
        db.add(report)
        db.commit()
        db.refresh(report)
        report_id = report.id
        created_at = report.created_at

    return {
        "id": report_id,
        "model_name": mv.model_name,
        "model_version": mv.version,
        "reference_window": "Training Reference (n=1000)",
        "evaluation_window": f"Last {window_days} days (n={len(cur_df)})",
        "sample_size": len(cur_df),
        "overall_psi": drift_res["overall_psi"],
        "prediction_psi": drift_res["prediction_psi"],
        "missing_feature_rate": drift_res["missing_feature_rate"],
        "alert_triggered": drift_res["alert_triggered"],
        "alert_level": drift_res["alert_level"],
        "real_world_metrics_available": real_world_available,
        "real_world_metrics": real_world_metrics,
        "real_world_status_message": real_world_msg,
        "features": drift_res["features"],
        "created_at": created_at,
    }
