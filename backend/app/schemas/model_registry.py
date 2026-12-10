from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel


class ModelMetricSplit(BaseModel):
    split_name: str
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    roc_auc: float
    pr_auc: float
    brier_score: float
    confusion_matrix: dict[str, Any]
    roc_curve: dict[str, Any]
    pr_curve: dict[str, Any]
    calibration_curve: dict[str, Any]
    global_importance: list[dict[str, Any]]


class ModelVersionSummary(BaseModel):
    id: int
    model_name: str
    version: str
    algorithm: str
    dataset_name: str
    dataset_version: str
    dataset_license: str
    artifact_checksum_sha256: str
    status: str
    is_active: bool
    hyperparameters: dict[str, Any]
    feature_schema: dict[str, Any]
    limitations_text: str
    trained_at: datetime
    activated_at: Optional[datetime]
    validation_roc_auc: Optional[float] = None
    test_roc_auc: Optional[float] = None
    test_pr_auc: Optional[float] = None
    test_brier_score: Optional[float] = None


class ModelMetricsDetailResponse(BaseModel):
    model: ModelVersionSummary
    metrics: list[ModelMetricSplit]


class ModelActionResponse(BaseModel):
    message: str
    active_model: ModelVersionSummary
