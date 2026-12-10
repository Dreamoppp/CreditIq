from datetime import datetime, timezone

from sqlalchemy import JSON, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Applicant(Base):
    __tablename__ = "applicants"
    __table_args__ = (
        CheckConstraint("annual_income > 0", name="ck_applicant_income_pos"),
        CheckConstraint("loan_amount > 0", name="ck_applicant_loan_pos"),
        CheckConstraint("credit_utilization >= 0 AND credit_utilization <= 1", name="ck_applicant_util_range"),
        Index("ix_applicants_loan_purpose", "loan_purpose"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_ref: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    annual_income: Mapped[float] = mapped_column(Float, nullable=False)
    employment_duration_years: Mapped[float] = mapped_column(Float, nullable=False)
    loan_amount: Mapped[float] = mapped_column(Float, nullable=False)
    loan_tenure_months: Mapped[int] = mapped_column(Integer, nullable=False)
    interest_rate: Mapped[float] = mapped_column(Float, nullable=False)
    existing_debt: Mapped[float] = mapped_column(Float, nullable=False)
    debt_to_income_ratio: Mapped[float] = mapped_column(Float, nullable=False)
    credit_utilization: Mapped[float] = mapped_column(Float, nullable=False)
    credit_history_years: Mapped[float] = mapped_column(Float, nullable=False)
    missed_payments_count: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_defaults_count: Mapped[int] = mapped_column(Integer, nullable=False)
    loan_purpose: Mapped[str] = mapped_column(String(60), nullable=False)
    home_ownership: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    assessments: Mapped[list["Assessment"]] = relationship("Assessment", back_populates="applicant")


class Assessment(Base):
    __tablename__ = "assessments"
    __table_args__ = (
        Index("ix_assessments_created_at", "created_at"),
        Index("ix_assessments_created_by", "created_by"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assessment_reference: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    applicant_id: Mapped[int] = mapped_column(ForeignKey("applicants.id", ondelete="RESTRICT"), nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    batch_job_id: Mapped[int | None] = mapped_column(
        ForeignKey("batch_jobs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    human_review_status: Mapped[str] = mapped_column(String(40), default="pending_review", nullable=False)
    observed_default_label: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    applicant: Mapped["Applicant"] = relationship("Applicant", back_populates="assessments")
    prediction: Mapped["PredictionResult | None"] = relationship(
        "PredictionResult", back_populates="assessment", uselist=False, cascade="all, delete-orphan"
    )
    review_notes: Mapped[list["ReviewNote"]] = relationship(
        "ReviewNote", back_populates="assessment", cascade="all, delete-orphan", order_by="ReviewNote.created_at.desc()"
    )


class PredictionResult(Base):
    __tablename__ = "prediction_results"
    __table_args__ = (
        CheckConstraint("default_probability >= 0 AND default_probability <= 1", name="ck_pred_prob_range"),
        Index("ix_prediction_results_risk_cat", "risk_category"),
        Index("ix_prediction_results_predicted_at", "predicted_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    model_version_id: Mapped[int] = mapped_column(
        ForeignKey("model_versions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    default_probability: Mapped[float] = mapped_column(Float, nullable=False)
    risk_category: Mapped[str] = mapped_column(String(20), nullable=False)
    threshold_low: Mapped[float] = mapped_column(Float, nullable=False)
    threshold_high: Mapped[float] = mapped_column(Float, nullable=False)
    computed_ratios_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    assessment: Mapped["Assessment"] = relationship("Assessment", back_populates="prediction")
    model_version: Mapped["ModelVersion"] = relationship("ModelVersion")
    explanations: Mapped[list["PredictionExplanation"]] = relationship(
        "PredictionExplanation", back_populates="prediction_result", cascade="all, delete-orphan", order_by="PredictionExplanation.rank"
    )


class PredictionExplanation(Base):
    __tablename__ = "prediction_explanations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    prediction_result_id: Mapped[int] = mapped_column(
        ForeignKey("prediction_results.id", ondelete="CASCADE"), nullable=False, index=True
    )
    feature_name: Mapped[str] = mapped_column(String(80), nullable=False)
    feature_value: Mapped[str] = mapped_column(String(120), nullable=False)
    shap_value: Mapped[float] = mapped_column(Float, nullable=False)
    base_value: Mapped[float] = mapped_column(Float, nullable=False)
    explanation_scale: Mapped[str] = mapped_column(String(60), nullable=False)
    contribution_direction: Mapped[str] = mapped_column(String(20), nullable=False)
    rank: Mapped[int] = mapped_column(Integer, nullable=False)

    prediction_result: Mapped["PredictionResult"] = relationship("PredictionResult", back_populates="explanations")


class ReviewNote(Base):
    __tablename__ = "review_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    decision_recommendation: Mapped[str] = mapped_column(String(40), nullable=False)
    note_text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    assessment: Mapped["Assessment"] = relationship("Assessment", back_populates="review_notes")
    author: Mapped["User"] = relationship("User")
