from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DatasetVersion(Base):
    __tablename__ = "dataset_versions"
    __table_args__ = (
        UniqueConstraint("name", "version", name="uq_dataset_name_version"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    source_license: Mapped[str] = mapped_column(String(255), nullable=False)
    provenance_notes: Mapped[str] = mapped_column(Text, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    feature_schema_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    model_versions: Mapped[list["ModelVersion"]] = relationship("ModelVersion", back_populates="dataset_version")


class ModelVersion(Base):
    __tablename__ = "model_versions"
    __table_args__ = (
        UniqueConstraint("model_name", "version", name="uq_model_name_version"),
        Index("ix_model_versions_active", "is_active", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    dataset_version_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="RESTRICT"), nullable=False
    )
    feature_schema_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(500), nullable=False)
    artifact_checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="challenger", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    hyperparameters_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    limitations_text: Mapped[str] = mapped_column(Text, nullable=False)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    activated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    dataset_version: Mapped["DatasetVersion"] = relationship("DatasetVersion", back_populates="model_versions")
    metrics: Mapped[list["ModelMetric"]] = relationship(
        "ModelMetric", back_populates="model_version", cascade="all, delete-orphan"
    )
    drift_reports: Mapped[list["DriftReport"]] = relationship(
        "DriftReport", back_populates="model_version", cascade="all, delete-orphan"
    )


class ModelMetric(Base):
    __tablename__ = "model_metrics"
    __table_args__ = (
        UniqueConstraint("model_version_id", "split_name", name="uq_model_metric_split"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_version_id: Mapped[int] = mapped_column(
        ForeignKey("model_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    split_name: Mapped[str] = mapped_column(String(30), nullable=False)
    accuracy: Mapped[float] = mapped_column(Float, nullable=False)
    precision: Mapped[float] = mapped_column(Float, nullable=False)
    recall: Mapped[float] = mapped_column(Float, nullable=False)
    f1_score: Mapped[float] = mapped_column(Float, nullable=False)
    roc_auc: Mapped[float] = mapped_column(Float, nullable=False)
    pr_auc: Mapped[float] = mapped_column(Float, nullable=False)
    brier_score: Mapped[float] = mapped_column(Float, nullable=False)
    confusion_matrix_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    roc_curve_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    pr_curve_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    calibration_curve_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    global_importance_json: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    model_version: Mapped["ModelVersion"] = relationship("ModelVersion", back_populates="metrics")


class DriftReport(Base):
    __tablename__ = "drift_reports"
    __table_args__ = (
        Index("ix_drift_reports_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_version_id: Mapped[int] = mapped_column(
        ForeignKey("model_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reference_window: Mapped[str] = mapped_column(String(100), nullable=False)
    evaluation_window: Mapped[str] = mapped_column(String(100), nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False)
    overall_psi: Mapped[float] = mapped_column(Float, nullable=False)
    prediction_psi: Mapped[float] = mapped_column(Float, nullable=False)
    missing_feature_rate: Mapped[float] = mapped_column(Float, nullable=False)
    feature_drift_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    alert_triggered: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    alert_level: Mapped[str] = mapped_column(String(20), default="none", nullable=False)
    real_world_metrics_available: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    real_world_metrics_json: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    model_version: Mapped["ModelVersion"] = relationship("ModelVersion", back_populates="drift_reports")
