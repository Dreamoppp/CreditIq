from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.security import ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR
from app.database.session import get_db
from app.models.assessment import PredictionResult
from app.models.auth import User
from app.models.ml import DriftReport
from app.schemas.monitoring import DriftMonitoringResponse, DriftReportResponse
from app.services.audit_service import record_audit_event
from app.services.drift_service import compute_and_store_drift

router = APIRouter(prefix="/monitoring", tags=["Drift & Model Monitoring"])


@router.get("/drift", response_model=DriftMonitoringResponse)
def get_drift_monitoring(
    window_days: int = Query(default=30, ge=1, le=365),
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
) -> DriftMonitoringResponse:
    latest = compute_and_store_drift(db, window_days=window_days, persist=False)
    history_rows = db.scalars(select(DriftReport).order_by(DriftReport.created_at.desc()).limit(20)).all()
    history = [
        {
            "id": h.id,
            "overall_psi": h.overall_psi,
            "prediction_psi": h.prediction_psi,
            "missing_feature_rate": h.missing_feature_rate,
            "sample_size": h.sample_size,
            "alert_triggered": h.alert_triggered,
            "alert_level": h.alert_level,
            "created_at": h.created_at.isoformat(),
        }
        for h in reversed(history_rows)
    ]

    avg_latency = db.scalar(select(func.avg(PredictionResult.latency_ms))) or 0.0
    total_preds = db.scalar(select(func.count(PredictionResult.id))) or 0

    return DriftMonitoringResponse(
        latest_report=DriftReportResponse(**latest),
        history=history,
        operational_metrics={
            "total_predictions_served": int(total_preds),
            "avg_inference_latency_ms": round(float(avg_latency), 2),
        },
    )


@router.post("/drift/run", response_model=DriftReportResponse, status_code=201)
def trigger_drift_snapshot(
    request: Request,
    window_days: int = Query(default=30, ge=1, le=365),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST)),
    db: Session = Depends(get_db),
) -> DriftReportResponse:
    report = compute_and_store_drift(db, window_days=window_days, persist=True)
    record_audit_event(
        db,
        actor_id=current_user.id,
        actor_email=current_user.email,
        action="monitoring.drift_snapshot",
        resource_type="drift_report",
        resource_id=str(report["id"]) if report["id"] else None,
        ip_address=request.client.host if request.client else None,
        details={"overall_psi": report["overall_psi"], "alert_level": report["alert_level"]},
        commit=True,
    )
    return DriftReportResponse(**report)
