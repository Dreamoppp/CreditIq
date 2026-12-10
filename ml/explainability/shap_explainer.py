"""SHAP Explainability integration in probability space with grouped categorical attribution."""

from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import shap

from ml.features.contract import CATEGORICAL_FEATURES, FEATURE_LABELS, NUMERIC_FEATURES, ENGINEERED_FEATURES


EXPLANATION_SCALE = "probability (expected default probability shift)"


def _map_transformed_feature_to_raw(transformed_name: str) -> str:
    for cat in CATEGORICAL_FEATURES:
        if transformed_name.startswith(f"{cat}_"):
            return cat
    return transformed_name


def _group_shap_values(
    shap_row: np.ndarray,
    transformed_names: List[str],
    raw_record: dict,
) -> List[dict]:
    grouped: Dict[str, float] = {}
    for val, tname in zip(shap_row, transformed_names):
        raw_name = _map_transformed_feature_to_raw(tname)
        grouped[raw_name] = grouped.get(raw_name, 0.0) + float(val)

    items = []
    for fname, s_val in grouped.items():
        raw_val = raw_record.get(fname, "N/A")
        if isinstance(raw_val, float):
            val_str = f"{raw_val:.4f}".rstrip("0").rstrip(".")
        else:
            val_str = str(raw_val)
        items.append(
            {
                "feature_name": fname,
                "display_name": FEATURE_LABELS.get(fname, fname),
                "feature_value": val_str,
                "shap_value": round(float(s_val), 6),
                "contribution_direction": "increases_risk" if s_val >= 0 else "reduces_risk",
            }
        )

    items.sort(key=lambda x: abs(x["shap_value"]), reverse=True)
    for idx, item in enumerate(items, start=1):
        item["rank"] = idx
    return items


def build_shap_explainer(preprocessor, classifier, X_train_raw: pd.DataFrame, max_background: int = 16):
    X_bg_raw = X_train_raw.sample(n=min(max_background, len(X_train_raw)), random_state=42)
    X_bg_tx = preprocessor.transform(X_bg_raw)
    feature_names = list(preprocessor.named_steps["column_transformer"].get_feature_names_out())

    def predict_pos_proba(X_tx: np.ndarray) -> np.ndarray:
        return classifier.predict_proba(X_tx)[:, 1]

    explainer = shap.PermutationExplainer(predict_pos_proba, X_bg_tx, feature_names=feature_names)
    return explainer, feature_names


def compute_global_feature_importance(
    preprocessor,
    classifier,
    X_sample_raw: pd.DataFrame,
    X_train_raw: pd.DataFrame,
    sample_size: int = 35,
) -> List[dict]:
    explainer, feature_names = build_shap_explainer(preprocessor, classifier, X_train_raw, max_background=16)
    eval_raw = X_sample_raw.sample(n=min(sample_size, len(X_sample_raw)), random_state=42)
    eval_tx = preprocessor.transform(eval_raw)
    max_evals = max(2 * len(feature_names) + 1, 60)
    shap_exp = explainer(eval_tx, max_evals=max_evals, silent=True)
    vals = np.asarray(shap_exp.values)

    grouped_abs: Dict[str, List[float]] = {}
    for col_idx, tname in enumerate(feature_names):
        raw_name = _map_transformed_feature_to_raw(tname)
        grouped_abs.setdefault(raw_name, [])
    # Sum dummy contributions per row first before taking mean(|SHAP|)
    row_grouped = {k: np.zeros(vals.shape[0]) for k in grouped_abs}
    for col_idx, tname in enumerate(feature_names):
        raw_name = _map_transformed_feature_to_raw(tname)
        row_grouped[raw_name] += vals[:, col_idx]

    result = []
    for raw_name, arr in row_grouped.items():
        mean_abs = float(np.mean(np.abs(arr)))
        result.append(
            {
                "feature_name": raw_name,
                "display_name": FEATURE_LABELS.get(raw_name, raw_name),
                "mean_abs_shap": round(mean_abs, 6),
            }
        )
    result.sort(key=lambda x: x["mean_abs_shap"], reverse=True)
    return result


def explain_single_prediction(
    bundle: dict,
    applicant_df: pd.DataFrame,
    engineered_record: dict,
) -> Tuple[float, float, List[dict], str]:
    """Compute exact SHAP explanations in probability space for a single applicant."""
    preprocessor = bundle["preprocessor"]
    classifier = bundle["classifier"]
    X_bg_tx = bundle["shap_background_tx"]
    feature_names = bundle["transformed_feature_names"]

    def predict_pos_proba(X_tx: np.ndarray) -> np.ndarray:
        return classifier.predict_proba(X_tx)[:, 1]

    X_tx = preprocessor.transform(applicant_df)
    predicted_prob = float(predict_pos_proba(X_tx)[0])

    explainer = shap.PermutationExplainer(predict_pos_proba, X_bg_tx, feature_names=feature_names)
    max_evals = max(2 * len(feature_names) + 1, 60)
    explanation = explainer(X_tx, max_evals=max_evals, silent=True)
    base_value = float(np.atleast_1d(explanation.base_values)[0])
    shap_row = np.asarray(explanation.values[0], dtype=float)

    items = _group_shap_values(shap_row, feature_names, engineered_record)
    for item in items:
        item["base_value"] = round(base_value, 6)
        item["explanation_scale"] = EXPLANATION_SCALE

    top_pos = [i for i in items if i["shap_value"] > 0][:2]
    top_neg = [i for i in items if i["shap_value"] < 0][:2]
    pos_text = ", ".join(f"{i['display_name']} (+{i['shap_value']*100:.1f} pp)" for i in top_pos) or "none"
    neg_text = ", ".join(f"{i['display_name']} ({i['shap_value']*100:.1f} pp)" for i in top_neg) or "none"

    summary = (
        f"Starting from the baseline portfolio default probability of {base_value*100:.1f}%, "
        f"this profile is estimated at {predicted_prob*100:.1f}%. "
        f"Primary risk-increasing drivers: {pos_text}. "
        f"Primary risk-mitigating factors: {neg_text}."
    )
    return predicted_prob, base_value, items, summary
