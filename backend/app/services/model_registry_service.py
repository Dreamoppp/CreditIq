from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Optional

import joblib
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.middleware.metrics_middleware import MODEL_AVAILABILITY_GAUGE
from app.models.auth import User
from app.models.ml import DatasetVersion, ModelMetric, ModelVersion
from app.services.audit_service import record_audit_event


_MODEL_CACHE: dict[tuple[int, str], dict] = {}


def clear_model_cache() -> None:
    _MODEL_CACHE.clear()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sync_manifest_to_db(db: Session, artifacts_dir: Optional[Path] = None) -> int:
    settings = get_settings()
    base_dir = artifacts_dir or settings.artifacts_path
    manifest_path = base_dir / "registry_manifest.json"
    if not manifest_path.exists():
        return 0

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    ds_meta = manifest["dataset"]

    dataset_row = db.scalar(
        select(DatasetVersion).where(
            DatasetVersion.name == ds_meta["name"],
            DatasetVersion.version == ds_meta["version"],
        )
    )
    if dataset_row is None:
        dataset_row = DatasetVersion(
            name=ds_meta["name"],
            version=ds_meta["version"],
            source_license=ds_meta["license"],
            provenance_notes=ds_meta["provenance"],
            row_count=int(ds_meta["row_count"]),
            feature_schema_json=ds_meta["feature_schema"],
            checksum_sha256=ds_meta["checksum_sha256"],
        )
        db.add(dataset_row)
        db.flush()

    any_active_in_db = db.scalar(select(ModelVersion).where(ModelVersion.is_active.is_(True))) is not None
    synced_count = 0

    for m in manifest.get("models", []):
        mv = db.scalar(
            select(ModelVersion).where(
                ModelVersion.model_name == m["model_name"],
                ModelVersion.version == m["version"],
            )
        )
        if mv is None:
            is_active = bool(m["is_active"]) and not any_active_in_db
            mv = ModelVersion(
                model_name=m["model_name"],
                version=m["version"],
                algorithm=m["algorithm"],
                dataset_version_id=dataset_row.id,
                feature_schema_json=ds_meta["feature_schema"],
                artifact_path=m["artifact_rel_path"],
                artifact_checksum_sha256=m["artifact_checksum_sha256"],
                status="champion" if is_active else m["status"],
                is_active=is_active,
                hyperparameters_json=m.get("hyperparameters", {}),
                limitations_text=m["limitations_text"],
                trained_at=datetime.fromisoformat(m["trained_at"]),
                activated_at=datetime.now(timezone.utc) if is_active else None,
            )
            db.add(mv)
            db.flush()
            synced_count += 1

        for split_key, split_name in [("validation_metrics", "validation"), ("test_metrics", "test")]:
            metrics_data = m.get(split_key)
            if not metrics_data:
                continue
            existing_metric = db.scalar(
                select(ModelMetric).where(
                    ModelMetric.model_version_id == mv.id,
                    ModelMetric.split_name == split_name,
                )
            )
            if existing_metric is None:
                db.add(
                    ModelMetric(
                        model_version_id=mv.id,
                        split_name=split_name,
                        accuracy=metrics_data["accuracy"],
                        precision=metrics_data["precision"],
                        recall=metrics_data["recall"],
                        f1_score=metrics_data["f1_score"],
                        roc_auc=metrics_data["roc_auc"],
                        pr_auc=metrics_data["pr_auc"],
                        brier_score=metrics_data["brier_score"],
                        confusion_matrix_json=metrics_data["confusion_matrix"],
                        roc_curve_json=metrics_data["roc_curve"],
                        pr_curve_json=metrics_data["pr_curve"],
                        calibration_curve_json=metrics_data["calibration_curve"],
                        global_importance_json=m.get("global_importance", []),
                    )
                )

    db.commit()
    return synced_count


def get_active_model_record(db: Session) -> ModelVersion:
    mv = db.scalar(
        select(ModelVersion)
        .options(joinedload(ModelVersion.dataset_version), joinedload(ModelVersion.metrics))
        .where(ModelVersion.is_active.is_(True))
    )
    if mv is None:
        MODEL_AVAILABILITY_GAUGE.set(0)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No active ML model version is currently registered.",
        )
    return mv


def load_active_model_bundle(db: Session, artifacts_dir: Optional[Path] = None) -> tuple[ModelVersion, dict]:
    settings = get_settings()
    base_dir = artifacts_dir or settings.artifacts_path
    mv = get_active_model_record(db)

    cache_key = (mv.id, mv.artifact_checksum_sha256)
    if cache_key in _MODEL_CACHE:
        MODEL_AVAILABILITY_GAUGE.set(1)
        return mv, _MODEL_CACHE[cache_key]

    artifact_full_path = (base_dir / mv.artifact_path).resolve()
    if not artifact_full_path.exists():
        MODEL_AVAILABILITY_GAUGE.set(0)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Model artifact file missing for {mv.model_name} v{mv.version}.",
        )

    actual_checksum = _sha256_file(artifact_full_path)
    if actual_checksum != mv.artifact_checksum_sha256:
        MODEL_AVAILABILITY_GAUGE.set(0)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model artifact integrity verification failed (SHA-256 checksum mismatch).",
        )

    bundle = joblib.load(artifact_full_path)
    _MODEL_CACHE.clear()
    _MODEL_CACHE[cache_key] = bundle
    MODEL_AVAILABILITY_GAUGE.set(1)
    return mv, bundle


def activate_model_version(
    db: Session,
    model_id: int,
    actor: User,
    ip_address: Optional[str],
    action_type: str = "model.activated",
) -> ModelVersion:
    target = db.scalar(
        select(ModelVersion)
        .options(joinedload(ModelVersion.dataset_version), joinedload(ModelVersion.metrics))
        .where(ModelVersion.id == model_id)
    )
    if target is None:
        raise HTTPException(status_code=404, detail="Model version not found.")

    # Verify artifact integrity before activating
    settings = get_settings()
    artifact_full_path = (settings.artifacts_path / target.artifact_path).resolve()
    if not artifact_full_path.exists():
        raise HTTPException(status_code=400, detail="Cannot activate model: artifact file is missing.")
    if _sha256_file(artifact_full_path) != target.artifact_checksum_sha256:
        raise HTTPException(status_code=400, detail="Cannot activate model: artifact checksum mismatch.")

    current_actives = db.scalars(select(ModelVersion).where(ModelVersion.is_active.is_(True))).all()
    prev_names = []
    for prev in current_actives:
        if prev.id != target.id:
            prev.is_active = False
            prev.status = "archived" if action_type == "model.rollback" else "challenger"
            prev_names.append(f"{prev.model_name}:{prev.version}")

    target.is_active = True
    target.status = "champion"
    target.activated_at = datetime.now(timezone.utc)
    target.activated_by = actor.id

    record_audit_event(
        db,
        actor_id=actor.id,
        actor_email=actor.email,
        action=action_type,
        resource_type="model_version",
        resource_id=str(target.id),
        ip_address=ip_address,
        details={
            "model_name": target.model_name,
            "version": target.version,
            "previous_active": prev_names,
        },
    )
    db.commit()
    clear_model_cache()
    MODEL_AVAILABILITY_GAUGE.set(1)
    db.refresh(target)
    return target
