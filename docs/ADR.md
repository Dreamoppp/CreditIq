# CreditIQ — Architecture Decision Records (ADRs)

## ADR-001: Pure JavaScript + JSX Frontend (Zero TypeScript)
- **Context:** Project standards mandate React + Vite using ES6+ JavaScript and JSX exclusively.
- **Decision:** Enforce `.js` and `.jsx` across `frontend/src` and `frontend/tests`, verified automatically by both Vitest (`findTsFiles`) and GitHub Actions CI.
- **Consequences:** Rapid iteration without type compilation overhead; strict runtime prop hygiene and input validation at the Pydantic backend boundary.

## ADR-002: Leakage-Free Preprocessing Inside Scikit-Learn Pipelines
- **Context:** Fitting scalers, imputers, or encoders on the full dataset leaks test distribution statistics into training.
- **Decision:** Wrap `DomainFeatureEngineer`, `SimpleImputer`, `RobustScaler`, and `OneHotEncoder` inside a `Pipeline` fitted strictly on the training split and CV training folds. Hold out a 15% stratified `test_holdout.csv` untouched until final evaluation.
- **Consequences:** Evaluation metrics reflect true out-of-sample generalization.

## ADR-003: Probability-Space Grouped SHAP Explanations
- **Context:** Raw tree/linear margins (log-odds) and fragmented one-hot dummy SHAP values are difficult for credit analysts to interpret and can mismatch calibrated probabilities.
- **Decision:** Compute Shapley attributions directly on the active model's `predict_proba[:, 1]` output via `PermutationExplainer` and group one-hot dummy SHAP values back to their parent categorical features (`loan_purpose`, `home_ownership`), preserving exact additivity (`base_value + sum(shap_values) ≈ predicted_probability`).
- **Consequences:** Explanations match the displayed probability scale transparently.

## ADR-004: SHA-256 Artifact Integrity Verification
- **Context:** Serialized `joblib` models can be tampered with or corrupted on disk.
- **Decision:** Store the SHA-256 digest of every serialized `.joblib` bundle in `model_versions.artifact_checksum_sha256` and verify it on every cache miss before loading. Mismatches fail closed with HTTP `503`.
- **Consequences:** Strong supply-chain and runtime integrity for inference artifacts.

## ADR-005: Configurable Ports & Graceful Redis Fallback for Local Windows Development
- **Context:** Developer workstations frequently run PostgreSQL (`5432`) or local dev servers (`8000`, `5173`) and may lack a local Redis daemon.
- **Decision:** Expose all service ports via `.env` (`BACKEND_PORT=8010`, `FRONTEND_PORT=5180`, `POSTGRES_PORT=5433`, `REDIS_PORT=6380`) and automatically fall back to a thread-safe in-memory sliding-window rate limiter when Redis is unreachable.
- **Consequences:** Zero port conflicts and seamless local/Docker parity.
