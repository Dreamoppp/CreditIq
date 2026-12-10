"""Shared feature contract between the ML training pipeline and FastAPI inference service."""

from dataclasses import dataclass
from typing import Dict, List


LOAN_PURPOSES: List[str] = [
    "debt_consolidation",
    "home_improvement",
    "small_business",
    "education",
    "auto",
    "medical",
    "personal",
]

HOME_OWNERSHIP_TYPES: List[str] = [
    "rent",
    "mortgage",
    "own",
    "other",
]

NUMERIC_FEATURES: List[str] = [
    "annual_income",
    "employment_duration_years",
    "loan_amount",
    "loan_tenure_months",
    "interest_rate",
    "existing_debt",
    "debt_to_income_ratio",
    "credit_utilization",
    "credit_history_years",
    "missed_payments_count",
    "previous_defaults_count",
]

CATEGORICAL_FEATURES: List[str] = [
    "loan_purpose",
    "home_ownership",
]

ENGINEERED_FEATURES: List[str] = [
    "loan_to_income_ratio",
    "monthly_installment_estimate",
    "payment_to_monthly_income",
]

RAW_FEATURES: List[str] = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET_COLUMN = "default_label"

FEATURE_LABELS: Dict[str, str] = {
    "annual_income": "Annual Income ($)",
    "employment_duration_years": "Employment Duration (yrs)",
    "loan_amount": "Requested Loan Amount ($)",
    "loan_tenure_months": "Loan Tenure (months)",
    "interest_rate": "Interest Rate (%)",
    "existing_debt": "Existing Debt ($)",
    "debt_to_income_ratio": "Debt-to-Income Ratio",
    "credit_utilization": "Credit Utilization",
    "credit_history_years": "Credit History (yrs)",
    "missed_payments_count": "Missed Payments (24m)",
    "previous_defaults_count": "Previous Defaults",
    "loan_purpose": "Loan Purpose",
    "home_ownership": "Home Ownership",
    "loan_to_income_ratio": "Loan-to-Income Ratio",
    "monthly_installment_estimate": "Monthly Installment ($)",
    "payment_to_monthly_income": "Payment-to-Income Ratio",
}


@dataclass(frozen=True)
class FeatureBounds:
    min_value: float
    max_value: float


NUMERIC_BOUNDS: Dict[str, FeatureBounds] = {
    "annual_income": FeatureBounds(1000.0, 10_000_000.0),
    "employment_duration_years": FeatureBounds(0.0, 60.0),
    "loan_amount": FeatureBounds(500.0, 2_000_000.0),
    "loan_tenure_months": FeatureBounds(6.0, 360.0),
    "interest_rate": FeatureBounds(1.0, 45.0),
    "existing_debt": FeatureBounds(0.0, 5_000_000.0),
    "debt_to_income_ratio": FeatureBounds(0.0, 5.0),
    "credit_utilization": FeatureBounds(0.0, 1.0),
    "credit_history_years": FeatureBounds(0.0, 70.0),
    "missed_payments_count": FeatureBounds(0.0, 50.0),
    "previous_defaults_count": FeatureBounds(0.0, 20.0),
}


def get_feature_schema_dict() -> dict:
    return {
        "schema_version": "1.0.0",
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "engineered_features": ENGINEERED_FEATURES,
        "categorical_domains": {
            "loan_purpose": LOAN_PURPOSES,
            "home_ownership": HOME_OWNERSHIP_TYPES,
        },
        "target_column": TARGET_COLUMN,
        "excluded_sensitive_attributes": [
            "full_name",
            "email",
            "age",
            "gender",
            "race",
            "postal_code",
        ],
    }
