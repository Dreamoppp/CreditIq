"""Reproducible end-to-end CreditIQ ML training, calibration, evaluation, and artifact registration."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Dict, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, RandomizedSearchCV, StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier

from ml.data.dataset import save_dataset_with_metadata, validate_dataset_schema
from ml.data.eda import run_eda
from ml.evaluation.metrics import compute_classification_metrics, save_evaluation_plots
from ml.explainability.shap_explainer import compute_global_feature_importance
from ml.features.contract import RAW_FEATURES, TARGET_COLUMN, get_feature_schema_dict
from ml.preprocessing.pipeline import build_preprocessor


LIMITATIONS_DISCLOSURE = (
    "Educational credit risk decision-support model trained on the CreditIQ Benchmark Credit Risk Dataset v1.0.0. "
    "Probabilities reflect statistical patterns in synthetic historical profiles and must never be used as an "
    "autonomous lending approval or rejection engine. Subject to population shift and unobserved macroeconomic factors."
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _composite_selection_score(val_metrics: dict) -> float:
    return round(
        0.50 * val_metrics["roc_auc"]
        + 0.30 * val_metrics["pr_auc"]
        + 0.20 * (1.0 - val_metrics["brier_score"]),
        6,
    )


def run_training_pipeline(
    ml_root: Path | None = None,
    n_samples: int = 6000,
    random_state: int = 42,
) -> dict:
    if ml_root is None:
        ml_root = Path(__file__).resolve().parents[1]

    data_dir = ml_root / "data"
    processed_dir = data_dir / "processed"
    artifacts_dir = ml_root / "artifacts"
    models_dir = artifacts_dir / "models"
    figures_dir = artifacts_dir / "figures"

    processed_dir.mkdir(parents=True, exist_ok=True)
    models_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    # 1. Ingestion & schema validation
    csv_path, dataset_meta = save_dataset_with_metadata(data_dir, n_samples=n_samples, seed=random_state)
    df = pd.read_csv(csv_path)
    df = df.drop_duplicates().reset_index(drop=True)
    validate_dataset_schema(df, require_target=True)

    # 2. Exploratory Data Analysis
    eda_summary = run_eda(df, figures_dir)

    # 3. Leakage-safe Stratified Split: 70% Train, 15% Validation, 15% Isolated Test
    X = df[RAW_FEATURES].copy()
    y = df[TARGET_COLUMN].astype(int).to_numpy()

    X_train_val, X_test, y_train_val, y_test = train_test_split(
        X, y, test_size=0.15, stratify=y, random_state=random_state
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_train_val, y_train_val, test_size=(0.15 / 0.85), stratify=y_train_val, random_state=random_state
    )

    # Persist isolated splits for auditability
    train_df = X_train.copy()
    train_df[TARGET_COLUMN] = y_train
    val_df = X_val.copy()
    val_df[TARGET_COLUMN] = y_val
    test_df = X_test.copy()
    test_df[TARGET_COLUMN] = y_test
    train_df.to_csv(processed_dir / "train.csv", index=False)
    val_df.to_csv(processed_dir / "validation.csv", index=False)
    test_df.to_csv(processed_dir / "test_holdout.csv", index=False)

    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=random_state)

    # 4. Candidate Models (preprocessing fitted strictly inside CV folds & training split)
    candidates: Dict[str, dict] = {}

    # 4a. Logistic Regression
    lr_pipe = Pipeline([
        ("prep", build_preprocessor()),
        ("clf", LogisticRegression(max_iter=1000, random_state=random_state)),
    ])
    lr_search = GridSearchCV(
        lr_pipe,
        param_grid={"clf__C": [0.1, 0.5, 1.0, 2.5], "clf__class_weight": [None, "balanced"]},
        scoring="roc_auc",
        cv=cv,
        n_jobs=1,
    )
    lr_search.fit(X_train, y_train)
    best_lr_pipe = lr_search.best_estimator_
    candidates["logistic_regression"] = {
        "model_name": "creditiq_logistic_regression",
        "display_name": "Logistic Regression",
        "version": "1.0.0",
        "algorithm": "LogisticRegression (L2)",
        "preprocessor": best_lr_pipe.named_steps["prep"],
        "classifier": best_lr_pipe.named_steps["clf"],
        "pipeline_predict": best_lr_pipe,
        "hyperparameters": lr_search.best_params_,
    }

    # 4b. Random Forest (Tuned + Sigmoid Calibrated)
    rf_pipe = Pipeline([
        ("prep", build_preprocessor()),
        ("clf", RandomForestClassifier(random_state=random_state, n_jobs=1)),
    ])
    rf_search = RandomizedSearchCV(
        rf_pipe,
        param_distributions={
            "clf__n_estimators": [120, 180],
            "clf__max_depth": [6, 8, 12],
            "clf__min_samples_leaf": [4, 8, 15],
        },
        n_iter=6,
        scoring="roc_auc",
        cv=cv,
        random_state=random_state,
        n_jobs=1,
    )
    rf_search.fit(X_train, y_train)
    rf_prep = build_preprocessor()
    X_train_rf_tx = rf_prep.fit_transform(X_train, y_train)
    rf_best_params = {k.replace("clf__", ""): v for k, v in rf_search.best_params_.items()}
    rf_cal = CalibratedClassifierCV(
        estimator=RandomForestClassifier(**rf_best_params, random_state=random_state, n_jobs=1),
        method="sigmoid",
        cv=3,
    )
    rf_cal.fit(X_train_rf_tx, y_train)
    candidates["random_forest"] = {
        "model_name": "creditiq_random_forest",
        "display_name": "Random Forest (Calibrated)",
        "version": "1.0.0",
        "algorithm": "Calibrated RandomForestClassifier",
        "preprocessor": rf_prep,
        "classifier": rf_cal,
        "hyperparameters": {**rf_best_params, "calibration": "sigmoid"},
    }

    # 4c. XGBoost (Tuned + Sigmoid Calibrated)
    xgb_pipe = Pipeline([
        ("prep", build_preprocessor()),
        ("clf", XGBClassifier(
            eval_metric="logloss",
            random_state=random_state,
            n_jobs=1,
            tree_method="hist",
        )),
    ])
    xgb_search = RandomizedSearchCV(
        xgb_pipe,
        param_distributions={
            "clf__n_estimators": [100, 160],
            "clf__max_depth": [3, 4, 5],
            "clf__learning_rate": [0.04, 0.08, 0.12],
            "clf__subsample": [0.8, 0.95],
            "clf__colsample_bytree": [0.8, 0.95],
        },
        n_iter=8,
        scoring="roc_auc",
        cv=cv,
        random_state=random_state,
        n_jobs=1,
    )
    xgb_search.fit(X_train, y_train)
    xgb_prep = build_preprocessor()
    X_train_xgb_tx = xgb_prep.fit_transform(X_train, y_train)
    xgb_best_params = {k.replace("clf__", ""): v for k, v in xgb_search.best_params_.items()}
    xgb_cal = CalibratedClassifierCV(
        estimator=XGBClassifier(
            **xgb_best_params,
            eval_metric="logloss",
            random_state=random_state,
            n_jobs=1,
            tree_method="hist",
        ),
        method="sigmoid",
        cv=3,
    )
    xgb_cal.fit(X_train_xgb_tx, y_train)
    candidates["xgboost"] = {
        "model_name": "creditiq_xgboost",
        "display_name": "XGBoost (Calibrated)",
        "version": "1.0.0",
        "algorithm": "Calibrated XGBClassifier",
        "preprocessor": xgb_prep,
        "classifier": xgb_cal,
        "hyperparameters": {**xgb_best_params, "calibration": "sigmoid"},
    }

    # 5. Evaluate on Validation Split & Select Champion (Test set remains isolated)
    val_scores: Dict[str, float] = {}
    for key, cand in candidates.items():
        prep = cand["preprocessor"]
        clf = cand["classifier"]
        X_val_tx = prep.transform(X_val)
        val_prob = clf.predict_proba(X_val_tx)[:, 1]
        cand["validation_metrics"] = compute_classification_metrics(y_val, val_prob)
        val_scores[key] = _composite_selection_score(cand["validation_metrics"])
        cand["validation_composite_score"] = val_scores[key]

    champion_key = max(val_scores, key=lambda k: val_scores[k])

    # 6. Final Isolated Test Evaluation + Global SHAP Importance + Artifact Serialization
    trained_at = datetime.now(timezone.utc).isoformat()
    manifest_models = []

    for key, cand in candidates.items():
        prep = cand["preprocessor"]
        clf = cand["classifier"]
        X_test_tx = prep.transform(X_test)
        test_prob = clf.predict_proba(X_test_tx)[:, 1]
        cand["test_metrics"] = compute_classification_metrics(y_test, test_prob)

        global_imp = compute_global_feature_importance(prep, clf, X_val, X_train, sample_size=35)
        cand["global_importance"] = global_imp

        bg_raw = X_train.sample(n=min(16, len(X_train)), random_state=random_state)
        bg_tx = prep.transform(bg_raw)
        transformed_names = list(prep.named_steps["column_transformer"].get_feature_names_out())

        artifact_filename = f"{cand['model_name']}_v{cand['version']}.joblib"
        artifact_path = models_dir / artifact_filename
        bundle = {
            "model_name": cand["model_name"],
            "display_name": cand["display_name"],
            "version": cand["version"],
            "algorithm": cand["algorithm"],
            "preprocessor": prep,
            "classifier": clf,
            "shap_background_tx": bg_tx,
            "transformed_feature_names": transformed_names,
            "feature_schema": get_feature_schema_dict(),
            "limitations_text": LIMITATIONS_DISCLOSURE,
            "trained_at": trained_at,
        }
        joblib.dump(bundle, artifact_path, compress=3)
        checksum = _sha256_file(artifact_path)

        is_champion = key == champion_key
        if is_champion:
            # Save reference distribution + baseline probabilities for PSI drift monitoring
            ref_sample = X_train.sample(n=min(1000, len(X_train)), random_state=random_state).copy()
            ref_probs = clf.predict_proba(prep.transform(ref_sample))[:, 1]
            ref_sample["baseline_default_probability"] = ref_probs
            ref_sample.to_csv(artifacts_dir / "drift_reference_baseline.csv", index=False)

        manifest_models.append(
            {
                "key": key,
                "model_name": cand["model_name"],
                "display_name": cand["display_name"],
                "version": cand["version"],
                "algorithm": cand["algorithm"],
                "status": "champion" if is_champion else "challenger",
                "is_active": is_champion,
                "artifact_rel_path": f"models/{artifact_filename}",
                "artifact_checksum_sha256": checksum,
                "hyperparameters": cand["hyperparameters"],
                "validation_composite_score": cand["validation_composite_score"],
                "validation_metrics": cand["validation_metrics"],
                "test_metrics": cand["test_metrics"],
                "global_importance": cand["global_importance"],
                "limitations_text": LIMITATIONS_DISCLOSURE,
                "trained_at": trained_at,
            }
        )

    save_evaluation_plots(candidates, figures_dir)

    manifest = {
        "generated_at": trained_at,
        "dataset": dataset_meta,
        "split_sizes": {
            "train": int(len(X_train)),
            "validation": int(len(X_val)),
            "test_isolated": int(len(X_test)),
        },
        "eda_summary": {
            "default_rate": eda_summary["default_rate"],
            "row_count": eda_summary["row_count"],
            "missing_values": eda_summary["missing_values"],
        },
        "champion_selection_criterion": "0.50*ROC-AUC + 0.30*PR-AUC + 0.20*(1 - Brier Score) on validation split",
        "champion_model_name": candidates[champion_key]["model_name"],
        "models": manifest_models,
    }
    manifest_path = artifacts_dir / "registry_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    result = run_training_pipeline()
    print(f"Training complete. Champion: {result['champion_model_name']}")
    for m in result["models"]:
        vm = m["validation_metrics"]
        tm = m["test_metrics"]
        print(
            f" - {m['display_name']} [{m['status']}]: "
            f"Val ROC-AUC={vm['roc_auc']:.4f}, Test ROC-AUC={tm['roc_auc']:.4f}, "
            f"Test PR-AUC={tm['pr_auc']:.4f}, Test Brier={tm['brier_score']:.4f}"
        )
