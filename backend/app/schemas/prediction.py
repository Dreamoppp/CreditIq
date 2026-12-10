from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from ml.features.contract import HOME_OWNERSHIP_TYPES, LOAN_PURPOSES


class ApplicantInput(BaseModel):
    external_ref: Optional[str] = Field(default=None, max_length=80)
    annual_income: float = Field(gt=0, le=10_000_000)
    employment_duration_years: Optional[float] = Field(default=None, ge=0, le=60)
    loan_amount: float = Field(gt=0, le=2_000_000)
    loan_tenure_months: int = Field(ge=6, le=360)
    interest_rate: float = Field(ge=1.0, le=45.0)
    existing_debt: float = Field(ge=0, le=5_000_000)
    debt_to_income_ratio: Optional[float] = Field(default=None, ge=0, le=5.0)
    credit_utilization: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    credit_history_years: float = Field(ge=0, le=70)
    missed_payments_count: int = Field(ge=0, le=50)
    previous_defaults_count: int = Field(ge=0, le=20)
    loan_purpose: str
    home_ownership: str = "rent"

    @field_validator("loan_purpose")
    @classmethod
    def validate_loan_purpose(cls, v: str) -> str:
        norm = v.strip().lower()
        if norm not in LOAN_PURPOSES:
            raise ValueError(f"loan_purpose must be one of: {', '.join(LOAN_PURPOSES)}")
        return norm

    @field_validator("home_ownership")
    @classmethod
    def validate_home_ownership(cls, v: str) -> str:
        norm = v.strip().lower()
        if norm not in HOME_OWNERSHIP_TYPES:
            raise ValueError(f"home_ownership must be one of: {', '.join(HOME_OWNERSHIP_TYPES)}")
        return norm


class ShapContributionItem(BaseModel):
    feature_name: str
    display_name: str
    feature_value: str
    shap_value: float
    base_value: float
    explanation_scale: str
    contribution_direction: Literal["increases_risk", "reduces_risk"]
    rank: int


class PredictionResponse(BaseModel):
    assessment_id: int
    assessment_reference: str
    default_probability: float
    risk_category: Literal["Low", "Medium", "High"]
    threshold_low: float
    threshold_high: float
    computed_ratios: dict[str, Any]
    top_risk_factors: list[ShapContributionItem]
    explanation_summary: str
    explanation_scale: str
    model_version_id: int
    model_name: str
    model_version: str
    model_algorithm: str
    model_limitations: str
    human_review_status: str
    educational_disclaimer: str
    latency_ms: float
    predicted_at: datetime


class ExplanationResponse(BaseModel):
    assessment_id: int
    assessment_reference: str
    default_probability: float
    base_value: float
    explanation_scale: str
    summary: str
    contributions: list[ShapContributionItem]
    model_name: str
    model_version: str


class ReviewNoteCreate(BaseModel):
    decision_recommendation: Literal["pending_review", "reviewed_low_concern", "escalate_senior_review", "additional_verification"]
    note_text: str = Field(min_length=3, max_length=2000)


class ReviewNoteResponse(BaseModel):
    id: int
    author_email: str
    decision_recommendation: str
    note_text: str
    created_at: datetime


class ObservedOutcomeUpdate(BaseModel):
    observed_default_label: Literal[0, 1]


class AssessmentSummaryItem(BaseModel):
    assessment_id: int
    assessment_reference: str
    external_ref: Optional[str]
    annual_income: float
    loan_amount: float
    loan_purpose: str
    debt_to_income_ratio: float
    default_probability: float
    risk_category: str
    model_version: str
    model_name: str
    human_review_status: str
    observed_default_label: Optional[int]
    predicted_at: datetime


class AssessmentListResponse(BaseModel):
    items: list[AssessmentSummaryItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class AssessmentDetailResponse(BaseModel):
    assessment_id: int
    assessment_reference: str
    applicant: dict[str, Any]
    prediction: PredictionResponse
    review_notes: list[ReviewNoteResponse]
    observed_default_label: Optional[int]
    created_at: datetime
