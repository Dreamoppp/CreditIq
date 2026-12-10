from datetime import datetime, timezone
import time
from typing import Optional
import uuid

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.middleware.metrics_middleware import PREDICTION_LATENCY_SECONDS, PREDICTION_REQUESTS_TOTAL
from app.models.assessment import Applicant, Assessment, PredictionExplanation, PredictionResult
from app.models.auth import User
from app.models.governance import ApplicationSetting
from app.schemas.prediction import ApplicantInput, PredictionResponse, ShapContributionItem
from app.services.audit_service import record_audit_event
from app.services.model_registry_service import load_active_model_bundle
from ml.explainability.shap_explainer import EXPLANATION_SCALE, explain_single_prediction
from ml.features.contract import RAW_FEATURES
from ml.preprocessing.pipeline import compute_domain_ratios


EDUCATIONAL_DISCLAIMER = (
    "Educational Decision-Support Output Only: CreditIQ estimates statistical default risk on public/synthetic "
    "credit patterns and must never automatically approve or reject real loan applications."
)


def get_risk_thresholds(db: Session) -> tuple[float, float]:
    setting = db.scalar(select(ApplicationSetting).where(ApplicationSetting.key == "risk_thresholds"))
    if setting and isinstance(setting.value_json, dict):
        low_max = float(setting.value_json.get("low_risk_max", 0.25))
        med_max = float(setting.value_json.get("medium_risk_max", 0.60))
        if 0.05 <= low_max < med_max <= 0.95:
            return low_max, med_max
    return 0.25, 0.60


def classify_risk_category(prob: float, low_max: float, med_max: float) -> str:
    if prob < low_max:
        return "Low"
    if prob < med_max:
        return "Medium"
    return "High"


def run_single_assessment(
    db: Session,
    payload: ApplicantInput,
    actor: User,
    ip_address: Optional[str] = None,
    batch_job_id: Optional[int] = None,
    source: str = "single",
    commit: bool = True,
) -> PredictionResponse:
    t0 = time.perf_counter()
    mv, bundle = load_active_model_bundle(db)
    low_max, med_max = get_risk_thresholds(db)

    ratios = compute_domain_ratios(
        annual_income=payload.annual_income,
        loan_amount=payload.loan_amount,
        interest_rate=payload.interest_rate,
        loan_tenure_months=payload.loan_tenure_months,
        existing_debt=payload.existing_debt,
    )

    effective_dti = (
        float(payload.debt_to_income_ratio)
        if payload.debt_to_income_ratio is not None
        else ratios["computed_total_dti"]
    )

    model_row = {
        "annual_income": float(payload.annual_income),
        "employment_duration_years": float(payload.employment_duration_years)
        if payload.employment_duration_years is not None
        else np.nan,
        "loan_amount": float(payload.loan_amount),
        "loan_tenure_months": int(payload.loan_tenure_months),
        "interest_rate": float(payload.interest_rate),
        "existing_debt": float(payload.existing_debt),
        "debt_to_income_ratio": effective_dti,
        "credit_utilization": float(payload.credit_utilization)
        if payload.credit_utilization is not None
        else np.nan,
        "credit_history_years": float(payload.credit_history_years),
        "missed_payments_count": int(payload.missed_payments_count),
        "previous_defaults_count": int(payload.previous_defaults_count),
        "loan_purpose": payload.loan_purpose,
        "home_ownership": payload.home_ownership,
    }
    applicant_df = pd.DataFrame([model_row])[RAW_FEATURES]
    engineered_record = {**model_row, **ratios}

    prob, base_val, shap_items, summary = explain_single_prediction(bundle, applicant_df, engineered_record)
    prob = round(float(min(max(prob, 0.0), 1.0)), 6)
    risk_category = classify_risk_category(prob, low_max, med_max)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    applicant = Applicant(
        external_ref=payload.external_ref,
        annual_income=float(payload.annual_income),
        employment_duration_years=float(payload.employment_duration_years)
        if payload.employment_duration_years is not None
        else 0.0,
        loan_amount=float(payload.loan_amount),
        loan_tenure_months=int(payload.loan_tenure_months),
        interest_rate=float(payload.interest_rate),
        existing_debt=float(payload.existing_debt),
        debt_to_income_ratio=effective_dti,
        credit_utilization=float(payload.credit_utilization)
        if payload.credit_utilization is not None
        else 0.35,
        credit_history_years=float(payload.credit_history_years),
        missed_payments_count=int(payload.missed_payments_count),
        previous_defaults_count=int(payload.previous_defaults_count),
        loan_purpose=payload.loan_purpose,
        home_ownership=payload.home_ownership,
    )
    db.add(applicant)
    db.flush()

    assessment_ref = f"CIQ-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    assessment = Assessment(
        assessment_reference=assessment_ref,
        applicant_id=applicant.id,
        created_by=actor.id,
        batch_job_id=batch_job_id,
        human_review_status="pending_review",
    )
    db.add(assessment)
    db.flush()

    pred_result = PredictionResult(
        assessment_id=assessment.id,
        model_version_id=mv.id,
        default_probability=prob,
        risk_category=risk_category,
        threshold_low=low_max,
        threshold_high=med_max,
        computed_ratios_json=ratios,
        latency_ms=latency_ms,
    )
    db.add(pred_result)
    db.flush()

    for item in shap_items:
        db.add(
            PredictionExplanation(
                prediction_result_id=pred_result.id,
                feature_name=item["feature_name"],
                feature_value=item["feature_value"],
                shap_value=item["shap_value"],
                base_value=item["base_value"],
                explanation_scale=item["explanation_scale"],
                contribution_direction=item["contribution_direction"],
                rank=item["rank"],
            )
        )

    if source == "single":
        record_audit_event(
            db,
            actor_id=actor.id,
            actor_email=actor.email,
            action="assessment.created",
            resource_type="assessment",
            resource_id=assessment_ref,
            ip_address=ip_address,
            details={
                "model_name": mv.model_name,
                "model_version": mv.version,
                "risk_category": risk_category,
                "default_probability": prob,
            },
        )

    if commit:
        db.commit()
    else:
        db.flush()

    PREDICTION_REQUESTS_TOTAL.labels(risk_category=risk_category, source=source).inc()
    PREDICTION_LATENCY_SECONDS.observe(latency_ms / 1000.0)

    top_items = [ShapContributionItem(**item) for item in shap_items[:5]]
    return PredictionResponse(
        assessment_id=assessment.id,
        assessment_reference=assessment.assessment_reference,
        default_probability=prob,
        risk_category=risk_category,
        threshold_low=low_max,
        threshold_high=med_max,
        computed_ratios=ratios,
        top_risk_factors=top_items,
        explanation_summary=summary,
        explanation_scale=EXPLANATION_SCALE,
        model_version_id=mv.id,
        model_name=mv.model_name,
        model_version=mv.version,
        model_algorithm=mv.algorithm,
        model_limitations=mv.limitations_text,
        human_review_status=assessment.human_review_status,
        educational_disclaimer=EDUCATIONAL_DISCLAIMER,
        latency_ms=latency_ms,
        predicted_at=pred_result.predicted_at,
    )
