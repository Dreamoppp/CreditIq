"""Exploratory Data Analysis (EDA) script producing summary JSON and Matplotlib/Seaborn figures."""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from ml.features.contract import NUMERIC_FEATURES, TARGET_COLUMN


def run_eda(df: pd.DataFrame, figures_dir: Path) -> dict:
    figures_dir.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    # 1. Target class balance plot
    fig, ax = plt.subplots(figsize=(6, 4))
    counts = df[TARGET_COLUMN].value_counts().sort_index()
    ax.bar(["Non-Default (0)", "Default (1)"], [counts.get(0, 0), counts.get(1, 0)], color=["#0f2544", "#10b981"])
    ax.set_title("CreditIQ Benchmark Dataset — Target Class Distribution")
    ax.set_ylabel("Applicant Count")
    fig.tight_layout()
    fig.savefig(figures_dir / "eda_class_distribution.png", dpi=150)
    plt.close(fig)

    # 2. Correlation heatmap of numerical features + target
    fig, ax = plt.subplots(figsize=(10, 8))
    corr = df[NUMERIC_FEATURES + [TARGET_COLUMN]].corr(numeric_only=True)
    sns.heatmap(corr, annot=False, cmap="RdBu_r", center=0, ax=ax)
    ax.set_title("Numerical Feature Correlation Matrix")
    fig.tight_layout()
    fig.savefig(figures_dir / "eda_correlation_heatmap.png", dpi=150)
    plt.close(fig)

    # 3. Default rate by loan purpose
    fig, ax = plt.subplots(figsize=(8, 4))
    purpose_rates = df.groupby("loan_purpose")[TARGET_COLUMN].mean().sort_values(ascending=False)
    purpose_rates.plot(kind="bar", ax=ax, color="#1e3a5f")
    ax.set_title("Observed Default Rate by Loan Purpose")
    ax.set_ylabel("Default Rate")
    ax.set_xlabel("")
    plt.xticks(rotation=30, ha="right")
    fig.tight_layout()
    fig.savefig(figures_dir / "eda_default_by_purpose.png", dpi=150)
    plt.close(fig)

    summary = {
        "row_count": int(len(df)),
        "column_count": int(df.shape[1]),
        "default_count": int(df[TARGET_COLUMN].sum()),
        "non_default_count": int((1 - df[TARGET_COLUMN]).sum()),
        "default_rate": round(float(df[TARGET_COLUMN].mean()), 4),
        "missing_values": {col: int(cnt) for col, cnt in df.isna().sum().items() if cnt > 0},
        "numeric_summary": df[NUMERIC_FEATURES].describe().round(3).to_dict(),
        "purpose_default_rates": {k: round(float(v), 4) for k, v in purpose_rates.items()},
    }
    (figures_dir.parent / "eda_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
