"""Leakage-free feature engineering and preprocessing pipeline for CreditIQ."""

from typing import List

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, RobustScaler

from ml.features.contract import (
    CATEGORICAL_FEATURES,
    ENGINEERED_FEATURES,
    NUMERIC_FEATURES,
    RAW_FEATURES,
)


def compute_domain_ratios(annual_income: float, loan_amount: float, interest_rate: float, loan_tenure_months: int, existing_debt: float) -> dict:
    """Deterministic financial ratios computed strictly from application-time inputs."""
    safe_income = max(float(annual_income), 1.0)
    monthly_income = safe_income / 12.0
    monthly_rate = (float(interest_rate) / 100.0) / 12.0
    tenure = max(int(loan_tenure_months), 1)

    if monthly_rate > 0:
        factor = (1.0 + monthly_rate) ** tenure
        monthly_installment = float(loan_amount) * (monthly_rate * factor) / max(factor - 1.0, 1e-9)
    else:
        monthly_installment = float(loan_amount) / tenure

    loan_to_income = float(loan_amount) / safe_income
    payment_to_income = monthly_installment / max(monthly_income, 1.0)
    total_debt_to_income = (float(existing_debt) / 12.0 + monthly_installment) / max(monthly_income, 1.0)

    return {
        "loan_to_income_ratio": round(loan_to_income, 4),
        "monthly_installment_estimate": round(monthly_installment, 2),
        "payment_to_monthly_income": round(payment_to_income, 4),
        "computed_total_dti": round(total_debt_to_income, 4),
    }


class DomainFeatureEngineer(BaseEstimator, TransformerMixin):
    """Stateless transformer adding deterministic financial ratios without target leakage."""

    def fit(self, X: pd.DataFrame, y=None):
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        df = X[RAW_FEATURES].copy()
        income = pd.to_numeric(df["annual_income"], errors="coerce").fillna(1.0).clip(lower=1.0)
        loan_amt = pd.to_numeric(df["loan_amount"], errors="coerce").fillna(0.0).clip(lower=0.0)
        rate = pd.to_numeric(df["interest_rate"], errors="coerce").fillna(10.0).clip(lower=0.0)
        tenure = pd.to_numeric(df["loan_tenure_months"], errors="coerce").fillna(36).clip(lower=1)

        monthly_rate = (rate / 100.0) / 12.0
        factor = (1.0 + monthly_rate) ** tenure
        installment = np.where(
            monthly_rate > 0,
            loan_amt * (monthly_rate * factor) / np.maximum(factor - 1.0, 1e-9),
            loan_amt / tenure,
        )

        df["loan_to_income_ratio"] = loan_amt / income
        df["monthly_installment_estimate"] = installment
        df["payment_to_monthly_income"] = installment / np.maximum(income / 12.0, 1.0)
        return df


def build_preprocessor() -> Pipeline:
    all_numeric: List[str] = NUMERIC_FEATURES + ENGINEERED_FEATURES
    numeric_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", RobustScaler()),
        ]
    )
    categorical_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )

    col_tx = ColumnTransformer(
        transformers=[
            ("num", numeric_pipe, all_numeric),
            ("cat", categorical_pipe, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )

    return Pipeline(
        steps=[
            ("domain_features", DomainFeatureEngineer()),
            ("column_transformer", col_tx),
        ]
    )
