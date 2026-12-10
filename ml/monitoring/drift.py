"""Population Stability Index (PSI) and feature/prediction drift diagnostics."""

from typing import Dict, List

import numpy as np
import pandas as pd

from ml.features.contract import CATEGORICAL_FEATURES, FEATURE_LABELS, NUMERIC_FEATURES


EPSILON = 1e-4


def calculate_numeric_psi(reference: np.ndarray, current: np.ndarray, bins: int = 10) -> float:
    ref_clean = reference[~np.isnan(reference)]
    cur_clean = current[~np.isnan(current)]
    if len(ref_clean) == 0 or len(cur_clean) == 0:
        return 0.0

    quantiles = np.linspace(0, 100, bins + 1)
    edges = np.unique(np.percentile(ref_clean, quantiles))
    if len(edges) < 3:
        return 0.0
    edges[0] = -np.inf
    edges[-1] = np.inf

    ref_counts, _ = np.histogram(ref_clean, bins=edges)
    cur_counts, _ = np.histogram(cur_clean, bins=edges)

    ref_pct = np.clip(ref_counts / max(len(ref_clean), 1), EPSILON, 1.0)
    cur_pct = np.clip(cur_counts / max(len(cur_clean), 1), EPSILON, 1.0)
    psi = float(np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct)))
    return round(max(psi, 0.0), 5)


def calculate_categorical_psi(reference: pd.Series, current: pd.Series) -> float:
    ref_dist = reference.fillna("MISSING").value_counts(normalize=True).to_dict()
    cur_dist = current.fillna("MISSING").value_counts(normalize=True).to_dict()
    categories = set(ref_dist.keys()) | set(cur_dist.keys())

    psi = 0.0
    for cat in categories:
        r = max(float(ref_dist.get(cat, 0.0)), EPSILON)
        c = max(float(cur_dist.get(cat, 0.0)), EPSILON)
        psi += (c - r) * np.log(c / r)
    return round(max(float(psi), 0.0), 5)


def evaluate_drift(
    reference_df: pd.DataFrame,
    current_df: pd.DataFrame,
    reference_probs: np.ndarray,
    current_probs: np.ndarray,
    psi_warning: float = 0.10,
    psi_critical: float = 0.25,
) -> dict:
    feature_reports: List[dict] = []
    psi_values: List[float] = []

    for col in NUMERIC_FEATURES:
        if col not in current_df.columns or col not in reference_df.columns:
            continue
        ref_arr = pd.to_numeric(reference_df[col], errors="coerce").to_numpy(dtype=float)
        cur_arr = pd.to_numeric(current_df[col], errors="coerce").to_numpy(dtype=float)
        psi = calculate_numeric_psi(ref_arr, cur_arr)
        psi_values.append(psi)
        feature_reports.append(
            {
                "feature_name": col,
                "display_name": FEATURE_LABELS.get(col, col),
                "feature_type": "numeric",
                "psi": psi,
                "reference_mean": round(float(np.nanmean(ref_arr)), 4),
                "current_mean": round(float(np.nanmean(cur_arr)), 4),
                "missing_rate": round(float(np.isnan(cur_arr).mean()), 4),
                "status": "critical" if psi >= psi_critical else ("warning" if psi >= psi_warning else "stable"),
            }
        )

    for col in CATEGORICAL_FEATURES:
        if col not in current_df.columns or col not in reference_df.columns:
            continue
        psi = calculate_categorical_psi(reference_df[col], current_df[col])
        psi_values.append(psi)
        feature_reports.append(
            {
                "feature_name": col,
                "display_name": FEATURE_LABELS.get(col, col),
                "feature_type": "categorical",
                "psi": psi,
                "missing_rate": round(float(current_df[col].isna().mean()), 4),
                "status": "critical" if psi >= psi_critical else ("warning" if psi >= psi_warning else "stable"),
            }
        )

    overall_psi = round(float(np.mean(psi_values)) if psi_values else 0.0, 5)
    prediction_psi = calculate_numeric_psi(reference_probs, current_probs)
    missing_cells = current_df[NUMERIC_FEATURES + CATEGORICAL_FEATURES].isna().sum().sum()
    total_cells = max(len(current_df) * (len(NUMERIC_FEATURES) + len(CATEGORICAL_FEATURES)), 1)
    missing_feature_rate = round(float(missing_cells / total_cells), 5)

    max_psi = max([overall_psi, prediction_psi] + psi_values, default=0.0)
    if max_psi >= psi_critical:
        alert_level = "critical"
        alert_triggered = True
    elif max_psi >= psi_warning:
        alert_level = "warning"
        alert_triggered = True
    else:
        alert_level = "none"
        alert_triggered = False

    feature_reports.sort(key=lambda x: x["psi"], reverse=True)
    return {
        "overall_psi": overall_psi,
        "prediction_psi": prediction_psi,
        "missing_feature_rate": missing_feature_rate,
        "alert_triggered": alert_triggered,
        "alert_level": alert_level,
        "features": feature_reports,
    }
