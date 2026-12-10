import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from ml.data.dataset import generate_benchmark_dataset, validate_dataset_schema
from ml.explainability.shap_explainer import EXPLANATION_SCALE, explain_single_prediction
from ml.features.contract import RAW_FEATURES
from ml.monitoring.drift import evaluate_drift
from ml.preprocessing.pipeline import build_preprocessor, compute_domain_ratios


ML_ROOT = Path(__file__).resolve().parents[1]


def test_dataset_schema_and_no_protected_attributes():
    df = generate_benchmark_dataset(n_samples=300, seed=7)
    validate_dataset_schema(df, require_target=True)
    forbidden = {"name", "full_name", "email", "ssn", "gender", "race", "age", "postal_code"}
    assert forbidden.isdisjoint(set(RAW_FEATURES))

    bad_df = df.drop(columns=["annual_income"])
    with pytest.raises(ValueError, match="missing required columns"):
        validate_dataset_schema(bad_df, require_target=True)


def test_preprocessor_handles_missing_and_unknown_categories():
    df = generate_benchmark_dataset(n_samples=200, seed=11)
    train_x = df[RAW_FEATURES].iloc[:150].copy()
    test_x = df[RAW_FEATURES].iloc[150:].copy()
    test_x.iloc[0, test_x.columns.get_loc("employment_duration_years")] = np.nan
    test_x.iloc[0, test_x.columns.get_loc("loan_purpose")] = "unseen_category"

    prep = build_preprocessor()
    X_train_tx = prep.fit_transform(train_x)
    X_test_tx = prep.transform(test_x)

    assert not np.isnan(X_train_tx).any()
    assert not np.isnan(X_test_tx).any()
    assert X_train_tx.shape[1] == X_test_tx.shape[1]


def test_domain_ratios_calculation():
    ratios = compute_domain_ratios(
        annual_income=60_000,
        loan_amount=12_000,
        interest_rate=12.0,
        loan_tenure_months=36,
        existing_debt=6_000,
    )
    assert ratios["loan_to_income_ratio"] == 0.2
    assert ratios["monthly_installment_estimate"] > 350.0
    assert 0.0 < ratios["payment_to_monthly_income"] < 0.2


def test_trained_artifacts_checksum_and_shap_consistency():
    manifest_path = ML_ROOT / "artifacts" / "registry_manifest.json"
    assert manifest_path.exists(), "Run ml.training.train before running artifact tests"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(manifest["models"]) >= 3

    champion = next(m for m in manifest["models"] if m["is_active"])
    artifact_path = ML_ROOT / "artifacts" / champion["artifact_rel_path"]
    assert artifact_path.exists()
    actual_sha = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
    assert actual_sha == champion["artifact_checksum_sha256"]

    bundle = joblib.load(artifact_path)
    sample_row = {
        "annual_income": 72000.0,
        "employment_duration_years": 4.5,
        "loan_amount": 18000.0,
        "loan_tenure_months": 36,
        "interest_rate": 11.5,
        "existing_debt": 14500.0,
        "debt_to_income_ratio": 0.28,
        "credit_utilization": 0.42,
        "credit_history_years": 8.0,
        "missed_payments_count": 0,
        "previous_defaults_count": 0,
        "loan_purpose": "debt_consolidation",
        "home_ownership": "mortgage",
    }
    ratios = compute_domain_ratios(72000.0, 18000.0, 11.5, 36, 14500.0)
    prob, base_val, items, summary = explain_single_prediction(
        bundle, pd.DataFrame([sample_row])[RAW_FEATURES], {**sample_row, **ratios}
    )
    assert 0.0 <= prob <= 1.0
    assert items[0]["explanation_scale"] == EXPLANATION_SCALE
    shap_sum = sum(i["shap_value"] for i in items)
    assert abs((base_val + shap_sum) - prob) < 0.02
    assert "baseline portfolio default probability" in summary.lower()


def test_drift_psi_detects_shift():
    ref_df = generate_benchmark_dataset(n_samples=500, seed=1)
    same_df = generate_benchmark_dataset(n_samples=300, seed=2)
    ref_probs = np.clip(np.linspace(0.05, 0.5, len(ref_df)), 0.01, 0.99)
    same_probs = np.clip(np.linspace(0.05, 0.5, len(same_df)), 0.01, 0.99)

    stable = evaluate_drift(ref_df, same_df, ref_probs, same_probs)
    assert stable["overall_psi"] < 0.15

    shifted_df = same_df.copy()
    shifted_df["annual_income"] = shifted_df["annual_income"] * 0.35
    shifted_df["credit_utilization"] = 0.95
    shifted_probs = np.full(len(shifted_df), 0.85)
    drifted = evaluate_drift(ref_df, shifted_df, ref_probs, shifted_probs)
    assert drifted["alert_triggered"] is True
    assert drifted["alert_level"] in {"warning", "critical"}
