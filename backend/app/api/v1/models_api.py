from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_roles
from app.core.security import ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR
from app.database.session import get_db
from app.models.auth import User
from app.models.ml import ModelVersion
from app.schemas.model_registry import (
    ModelActionResponse,
    ModelMetricsDetailResponse,
    ModelMetricSplit,
    ModelVersionSummary,
)
from app.services.model_registry_service import activate_model_version

router = APIRouter(prefix="/models", tags=["Model Registry & Evaluation"])


def _to_model_summary(mv: ModelVersion) -> ModelVersionSummary:
    val_m = next((m for m in mv.metrics if m.split_name == "validation"), None)
    test_m = next((m for m in mv.metrics if m.split_name == "test"), None)
    return ModelVersionSummary(
        id=mv.id,
        model_name=mv.model_name,
        version=mv.version,
        algorithm=mv.algorithm,
        dataset_name=mv.dataset_version.name if mv.dataset_version else "Unknown",
        dataset_version=mv.dataset_version.version if mv.dataset_version else "1.0.0",
        dataset_license=mv.dataset_version.source_license if mv.dataset_version else "N/A",
        artifact_checksum_sha256=mv.artifact_checksum_sha256,
        status=mv.status,
        is_active=mv.is_active,
        hyperparameters=mv.hyperparameters_json,
        feature_schema=mv.feature_schema_json,
        limitations_text=mv.limitations_text,
        trained_at=mv.trained_at,
        activated_at=mv.activated_at,
        validation_roc_auc=val_m.roc_auc if val_m else None,
        test_roc_auc=test_m.roc_auc if test_m else None,
        test_pr_auc=test_m.pr_auc if test_m else None,
        test_brier_score=test_m.brier_score if test_m else None,
    )


@router.get("", response_model=list[ModelVersionSummary])
def list_models(
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
) -> list[ModelVersionSummary]:
    models = db.scalars(
        select(ModelVersion)
        .options(joinedload(ModelVersion.dataset_version), joinedload(ModelVersion.metrics))
        .order_by(ModelVersion.is_active.desc(), ModelVersion.id.asc())
    ).unique().all()
    return [_to_model_summary(m) for m in models]


@router.get("/{model_id}/metrics", response_model=ModelMetricsDetailResponse)
def get_model_metrics(
    model_id: int,
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
) -> ModelMetricsDetailResponse:
    mv = db.scalar(
        select(ModelVersion)
        .options(joinedload(ModelVersion.dataset_version), joinedload(ModelVersion.metrics))
        .where(ModelVersion.id == model_id)
    )
    if mv is None:
        raise HTTPException(status_code=404, detail="Model version not found.")

    splits = [
        ModelMetricSplit(
            split_name=m.split_name,
            accuracy=m.accuracy,
            precision=m.precision,
            recall=m.recall,
            f1_score=m.f1_score,
            roc_auc=m.roc_auc,
            pr_auc=m.pr_auc,
            brier_score=m.brier_score,
            confusion_matrix=m.confusion_matrix_json,
            roc_curve=m.roc_curve_json,
            pr_curve=m.pr_curve_json,
            calibration_curve=m.calibration_curve_json,
            global_importance=m.global_importance_json,
        )
        for m in mv.metrics
    ]
    return ModelMetricsDetailResponse(model=_to_model_summary(mv), metrics=splits)


@router.post("/{model_id}/activate", response_model=ModelActionResponse)
def activate_model(
    model_id: int,
    request: Request,
    admin: User = Depends(require_roles(ROLE_ADMIN)),
    db: Session = Depends(get_db),
) -> ModelActionResponse:
    ip = request.client.host if request.client else None
    mv = activate_model_version(db, model_id, admin, ip, action_type="model.activated")
    return ModelActionResponse(
        message=f"Activated {mv.model_name} v{mv.version} as champion model.",
        active_model=_to_model_summary(mv),
    )


@router.post("/{model_id}/rollback", response_model=ModelActionResponse)
def rollback_model(
    model_id: int,
    request: Request,
    admin: User = Depends(require_roles(ROLE_ADMIN)),
    db: Session = Depends(get_db),
) -> ModelActionResponse:
    ip = request.client.host if request.client else None
    mv = activate_model_version(db, model_id, admin, ip, action_type="model.rollback")
    return ModelActionResponse(
        message=f"Rolled back active deployment to {mv.model_name} v{mv.version}.",
        active_model=_to_model_summary(mv),
    )
