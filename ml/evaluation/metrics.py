"""Model evaluation metrics, curves, and comparison chart generation."""

from pathlib import Path
from typing import Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)


def _downsample_xy(x: np.ndarray, y: np.ndarray, max_points: int = 40) -> List[dict]:
    if len(x) <= max_points:
        indices = np.arange(len(x))
    else:
        indices = np.unique(np.linspace(0, len(x) - 1, max_points, dtype=int))
    return [{"x": round(float(x[i]), 4), "y": round(float(y[i]), 4)} for i in indices]


def compute_classification_metrics(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> dict:
    y_pred = (y_prob >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = [int(v) for v in cm.ravel()]

    fpr, tpr, _ = roc_curve(y_true, y_prob)
    prec_curve, rec_curve, _ = precision_recall_curve(y_true, y_prob)
    prob_true, prob_pred = calibration_curve(y_true, y_prob, n_bins=10, strategy="quantile")

    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 4),
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp, "threshold": threshold},
        "roc_curve": {"points": _downsample_xy(fpr, tpr)},
        "pr_curve": {"points": _downsample_xy(rec_curve[::-1], prec_curve[::-1])},
        "calibration_curve": {
            "points": [
                {"mean_predicted": round(float(p), 4), "fraction_positive": round(float(t), 4)}
                for t, p in zip(prob_true, prob_pred)
            ]
        },
    }


def save_evaluation_plots(model_results: Dict[str, dict], figures_dir: Path) -> None:
    figures_dir.mkdir(parents=True, exist_ok=True)
    colors = {"logistic_regression": "#486581", "random_forest": "#0f2544", "xgboost": "#10b981"}

    # ROC Curve comparison
    fig, ax = plt.subplots(figsize=(6.5, 5))
    for name, res in model_results.items():
        pts = res["test_metrics"]["roc_curve"]["points"]
        ax.plot(
            [p["x"] for p in pts],
            [p["y"] for p in pts],
            label=f"{res['display_name']} (AUC={res['test_metrics']['roc_auc']:.3f})",
            color=colors.get(name, "#1e3a5f"),
            linewidth=2,
        )
    ax.plot([0, 1], [0, 1], "k--", alpha=0.4)
    ax.set_title("Test Set ROC Curve Comparison")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(figures_dir / "model_roc_comparison.png", dpi=150)
    plt.close(fig)

    # Calibration Curve comparison
    fig, ax = plt.subplots(figsize=(6.5, 5))
    for name, res in model_results.items():
        pts = res["test_metrics"]["calibration_curve"]["points"]
        ax.plot(
            [p["mean_predicted"] for p in pts],
            [p["fraction_positive"] for p in pts],
            marker="o",
            label=f"{res['display_name']} (Brier={res['test_metrics']['brier_score']:.3f})",
            color=colors.get(name, "#1e3a5f"),
            linewidth=2,
        )
    ax.plot([0, 1], [0, 1], "k--", alpha=0.4, label="Perfect Calibration")
    ax.set_title("Test Set Probability Calibration Curve")
    ax.set_xlabel("Mean Predicted Default Probability")
    ax.set_ylabel("Observed Default Fraction")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(figures_dir / "model_calibration_comparison.png", dpi=150)
    plt.close(fig)
