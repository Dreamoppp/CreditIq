from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel


class DriftFeatureItem(BaseModel):
    feature_name: str
    display_name: str
    feature_type: str
    psi: float
    reference_mean: Optional[float] = None
    current_mean: Optional[float] = None
    missing_rate: float
    status: str


class DriftReportResponse(BaseModel):
    id: Optional[int]
    model_name: str
    model_version: str
    reference_window: str
    evaluation_window: str
    sample_size: int
    overall_psi: float
    prediction_psi: float
    missing_feature_rate: float
    alert_triggered: bool
    alert_level: str
    real_world_metrics_available: bool
    real_world_metrics: Optional[dict[str, Any]]
    real_world_status_message: str
    features: list[DriftFeatureItem]
    created_at: datetime


class DriftMonitoringResponse(BaseModel):
    latest_report: DriftReportResponse
    history: list[dict[str, Any]]
    operational_metrics: dict[str, Any]
