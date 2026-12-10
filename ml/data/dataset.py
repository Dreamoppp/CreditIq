"""Reproducible credit risk dataset generator & provenance metadata."""

import hashlib
import json
from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd

from ml.features.contract import (
    CATEGORICAL_FEATURES,
    HOME_OWNERSHIP_TYPES,
    LOAN_PURPOSES,
    NUMERIC_FEATURES,
    RAW_FEATURES,
    TARGET_COLUMN,
    get_feature_schema_dict,
)


DATASET_NAME = "CreditIQ Benchmark Credit Risk Dataset"
DATASET_VERSION = "1.0.0"
DATASET_LICENSE = "CC0-1.0 (Educational Synthetic Credit Benchmark)"
DATASET_PROVENANCE = (
    "Deterministically generated synthetic consumer credit dataset (seed=42, n=6000) modeled on "
    "real-world underwriting mechanics (income, DTI, credit utilization, payment history, loan terms). "
    "Contains zero real individuals, zero PII, and zero protected demographic attributes."
)


def generate_benchmark_dataset(n_samples: int = 6000, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    annual_income = np.round(np.clip(rng.lognormal(mean=11.08, sigma=0.52, size=n_samples), 18_000, 350_000), 2)
    employment_duration_years = np.round(np.clip(rng.gamma(shape=2.4, scale=2.6, size=n_samples), 0.0, 38.0), 1)
    credit_history_years = np.round(np.clip(rng.gamma(shape=3.2, scale=3.1, size=n_samples), 0.5, 42.0), 1)

    existing_debt_ratio = np.clip(rng.beta(a=2.1, b=4.8, size=n_samples) * 0.95, 0.01, 0.95)
    existing_debt = np.round(annual_income * existing_debt_ratio, 2)

    loan_purpose = rng.choice(
        LOAN_PURPOSES,
        size=n_samples,
        p=[0.34, 0.16, 0.12, 0.10, 0.12, 0.07, 0.09],
    )
    home_ownership = rng.choice(
        HOME_OWNERSHIP_TYPES,
        size=n_samples,
        p=[0.41, 0.39, 0.16, 0.04],
    )

    loan_amount = np.round(
        np.clip(annual_income * rng.uniform(0.08, 0.62, size=n_samples), 2_000, 120_000),
        2,
    )
    loan_tenure_months = rng.choice([12, 24, 36, 48, 60, 72], size=n_samples, p=[0.08, 0.16, 0.34, 0.18, 0.18, 0.06])

    credit_utilization = np.round(np.clip(rng.beta(a=2.2, b=3.1, size=n_samples), 0.01, 0.99), 3)
    missed_payments_count = rng.poisson(lam=0.35 + 1.15 * credit_utilization, size=n_samples)
    missed_payments_count = np.clip(missed_payments_count, 0, 12)
    previous_defaults_count = rng.binomial(n=2, p=np.clip(0.03 + 0.05 * missed_payments_count, 0.02, 0.45), size=n_samples)

    # Risk-aware interest rate pricing (known at application time)
    base_rate = (
        6.2
        + 8.5 * credit_utilization
        + 1.6 * missed_payments_count
        + 3.2 * previous_defaults_count
        + np.where(loan_purpose == "small_business", 2.1, 0.0)
        + np.where(home_ownership == "rent", 1.1, 0.0)
        + rng.normal(0.0, 1.4, size=n_samples)
    )
    interest_rate = np.round(np.clip(base_rate, 4.25, 32.0), 2)

    monthly_rate = (interest_rate / 100.0) / 12.0
    factor = (1.0 + monthly_rate) ** loan_tenure_months
    monthly_installment = loan_amount * (monthly_rate * factor) / np.maximum(factor - 1.0, 1e-6)
    monthly_income = annual_income / 12.0
    debt_to_income_ratio = np.round(
        np.clip((existing_debt / 12.0 + monthly_installment) / np.maximum(monthly_income, 1.0), 0.02, 1.45),
        4,
    )

    # Latent default probability model (realistic, calibrated drivers + non-linear terms + irreducible noise)
    purpose_risk = np.select(
        [loan_purpose == "small_business", loan_purpose == "medical", loan_purpose == "personal", loan_purpose == "home_improvement"],
        [0.42, 0.25, 0.18, -0.22],
        default=0.0,
    )
    ownership_risk = np.select(
        [home_ownership == "rent", home_ownership == "own"],
        [0.24, -0.26],
        default=0.0,
    )

    logit = (
        -3.25
        + 2.35 * (debt_to_income_ratio - 0.35)
        + 1.85 * (credit_utilization - 0.42)
        + 0.48 * missed_payments_count
        + 0.85 * previous_defaults_count
        + 0.075 * (interest_rate - 12.0)
        - 0.055 * np.minimum(credit_history_years, 20.0)
        - 0.045 * np.minimum(employment_duration_years, 15.0)
        + 0.85 * np.maximum((loan_amount / annual_income) - 0.35, 0.0)
        + purpose_risk
        + ownership_risk
        + rng.normal(0.0, 0.45, size=n_samples)
    )
    prob = 1.0 / (1.0 + np.exp(-logit))
    default_label = rng.binomial(1, prob).astype(int)

    df = pd.DataFrame(
        {
            "annual_income": annual_income,
            "employment_duration_years": employment_duration_years,
            "loan_amount": loan_amount,
            "loan_tenure_months": loan_tenure_months,
            "interest_rate": interest_rate,
            "existing_debt": existing_debt,
            "debt_to_income_ratio": debt_to_income_ratio,
            "credit_utilization": credit_utilization,
            "credit_history_years": credit_history_years,
            "missed_payments_count": missed_payments_count,
            "previous_defaults_count": previous_defaults_count,
            "loan_purpose": loan_purpose,
            "home_ownership": home_ownership,
            TARGET_COLUMN: default_label,
        }
    )

    # Inject small controlled missingness (~2%) in non-critical columns to test imputation paths
    miss_emp = rng.random(n_samples) < 0.02
    miss_util = rng.random(n_samples) < 0.015
    df.loc[miss_emp, "employment_duration_years"] = np.nan
    df.loc[miss_util, "credit_utilization"] = np.nan
    return df


def validate_dataset_schema(df: pd.DataFrame, require_target: bool = True) -> None:
    required_cols = set(RAW_FEATURES + ([TARGET_COLUMN] if require_target else []))
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Dataset missing required columns: {sorted(missing)}")

    for col in NUMERIC_FEATURES:
        if not pd.api.types.is_numeric_dtype(df[col]):
            raise ValueError(f"Column '{col}' must be numeric.")

    for col in CATEGORICAL_FEATURES:
        if df[col].dropna().empty:
            raise ValueError(f"Categorical column '{col}' cannot be completely empty.")

    if require_target:
        unique_targets = set(df[TARGET_COLUMN].dropna().unique().tolist())
        if not unique_targets.issubset({0, 1}):
            raise ValueError(f"Target column '{TARGET_COLUMN}' must be binary 0/1, got {unique_targets}.")


def save_dataset_with_metadata(output_dir: Path, n_samples: int = 6000, seed: int = 42) -> Tuple[Path, dict]:
    raw_dir = output_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    csv_path = raw_dir / "creditiq_benchmark_v1.csv"
    meta_path = raw_dir / "creditiq_benchmark_v1.meta.json"

    df = generate_benchmark_dataset(n_samples=n_samples, seed=seed)
    validate_dataset_schema(df, require_target=True)
    df.to_csv(csv_path, index=False)

    checksum = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    metadata = {
        "name": DATASET_NAME,
        "version": DATASET_VERSION,
        "license": DATASET_LICENSE,
        "provenance": DATASET_PROVENANCE,
        "row_count": int(len(df)),
        "default_rate": round(float(df[TARGET_COLUMN].mean()), 4),
        "duplicate_rows": int(df.duplicated().sum()),
        "missing_counts": {k: int(v) for k, v in df.isna().sum().to_dict().items()},
        "checksum_sha256": checksum,
        "feature_schema": get_feature_schema_dict(),
    }
    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return csv_path, metadata
