# CreditIQ — System Architecture

## 1. High-Level System Architecture

```mermaid
flowchart LR
    U["Browser Client (React + Vite + Tailwind)"] -->|HTTPS / REST JSON| API["FastAPI Backend (/api/v1)"]
    API -->|Auth / RBAC / Rate Limit| MW["Security Middleware"]
    API -->|ORM + Transactions| DB["PostgreSQL (Primary Store)"]
    API -->|Cache / Rate Limit / Batch State| RD["Redis (with safe local fallback)"]
    API -->|Inference + SHAP| ML["ML Inference & Explainer Engine (Joblib Artifacts)"]
    ML -->|Reads Checksum-Verified Artifacts| ART["ml/artifacts/registry/"]
    API -->|/metrics| PROM["Prometheus"]
    PROM --> GRAF["Grafana Dashboards"]
```

---

## 2. Monorepo Layout
```text
CreditIq/
├── backend/
│   ├── app/
│   │   ├── api/            # Versioned FastAPI routers (/api/v1/*) & health/metrics
│   │   ├── core/           # Settings, security (JWT/bcrypt), logging, rate limiter, exceptions
│   │   ├── database/       # Engine, session factory, base, seed utilities
│   │   ├── middleware/     # Request ID, Prometheus metrics, sensitive-data masking
│   │   ├── models/         # SQLAlchemy ORM models
│   │   ├── repositories/   # Data-access helpers & query filters
│   │   ├── schemas/        # Pydantic v2 request/response DTOs
│   │   └── services/       # Business logic (auth, inference, SHAP, batch, drift, PDF, audit)
│   ├── alembic/            # Database migrations
│   ├── tests/              # Pytest unit, API, security, ML integration tests
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/     # Reusable UI primitives, charts, tables, layout widgets
│   │   ├── context/        # AuthContext, ThemeContext, ToastContext
│   │   ├── hooks/          # Custom hooks (useAuth, useApi, usePagination)
│   │   ├── layouts/        # AppShell (collapsible sidebar + topbar)
│   │   ├── pages/          # 12 enterprise pages + Login/Register
│   │   ├── services/       # Axios API client with token refresh interceptor
│   │   └── utils/          # Formatting, CSV helpers, risk colors, validation
│   ├── tests/              # Vitest + Testing Library tests
│   ├── Dockerfile
│   └── package.json
├── ml/
│   ├── data/               # Dataset generator/loader, provenance, raw/processed splits
│   ├── preprocessing/      # Schema validator, leakage-safe ColumnTransformer
│   ├── features/           # Feature definitions, domain ratios, schema contract
│   ├── training/           # Reproducible training & hyperparameter tuning + calibration
│   ├── evaluation/         # Metrics, ROC/PR/Calibration curves, champion selection, plots
│   ├── explainability/     # SHAP global & local waterfall explainer
│   ├── monitoring/         # PSI, prediction drift, missing rate calculator
│   ├── artifacts/          # Versioned serialized models, checksums, evaluation JSON, figures
│   └── tests/              # ML pipeline, leakage, SHAP consistency, drift tests
├── infrastructure/
│   ├── prometheus/         # prometheus.yml scrape config
│   └── grafana/            # Datasource + CreditIQ observability dashboard provisioning
├── scripts/                # Setup, seed, train, and verification scripts
├── docs/                   # ADRs, troubleshooting, API/ML notes
├── .github/workflows/      # CI pipeline (backend pytest, ml tests, frontend vitest/build)
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 3. Database Entity Relationship Diagram (Normalized PostgreSQL)

```mermaid
erDiagram
    roles ||--o{ users : "assigned_to"
    users ||--o{ assessments : "created_by"
    users ||--o{ batch_jobs : "uploaded_by"
    users ||--o{ review_notes : "authored_by"
    users ||--o{ audit_logs : "actor"
    applicants ||--o{ assessments : "evaluated_in"
    dataset_versions ||--o{ model_versions : "trained_on"
    model_versions ||--o{ model_metrics : "measured_by"
    model_versions ||--o{ prediction_results : "scored_with"
    model_versions ||--o{ drift_reports : "monitored_for"
    assessments ||--|| prediction_results : "produces"
    prediction_results ||--o{ prediction_explanations : "explained_by"
    assessments ||--o{ review_notes : "has_notes"
    batch_jobs ||--o{ batch_records : "contains"
    batch_records }o--|| assessments : "links_to"
```

### Core Tables
1. `roles` (`id`, `name` [Administrator, Risk Analyst, Auditor], `description`, `created_at`)
2. `users` (`id`, `email`, `full_name`, `hashed_password`, `role_id`, `is_active`, `created_at`, `updated_at`, `last_login_at`)
3. `applicants` (`id`, `external_ref`, `annual_income`, `employment_duration_years`, `loan_amount`, `loan_tenure_months`, `interest_rate`, `existing_debt`, `debt_to_income_ratio`, `credit_utilization`, `credit_history_years`, `missed_payments_count`, `previous_defaults_count`, `loan_purpose`, `home_ownership`, `created_at`)
4. `dataset_versions` (`id`, `name`, `version`, `source_license`, `row_count`, `feature_schema_json`, `checksum_sha256`, `created_at`)
5. `model_versions` (`id`, `model_name`, `version`, `algorithm`, `dataset_version_id`, `feature_schema_json`, `artifact_path`, `artifact_checksum_sha256`, `status` [champion/challenger/archived], `is_active`, `hyperparameters_json`, `limitations_text`, `trained_at`, `activated_at`, `activated_by`)
6. `model_metrics` (`id`, `model_version_id`, `split_name` [train_cv/validation/test], `accuracy`, `precision`, `recall`, `f1_score`, `roc_auc`, `pr_auc`, `brier_score`, `confusion_matrix_json`, `roc_curve_json`, `pr_curve_json`, `calibration_curve_json`, `global_importance_json`, `created_at`)
7. `assessments` (`id`, `assessment_reference`, `applicant_id`, `created_by`, `batch_job_id`, `human_review_status`, `observed_default_label`, `created_at`, `updated_at`)
8. `prediction_results` (`id`, `assessment_id`, `model_version_id`, `default_probability`, `risk_category`, `threshold_low`, `threshold_high`, `computed_ratios_json`, `latency_ms`, `predicted_at`)
9. `prediction_explanations` (`id`, `prediction_result_id`, `feature_name`, `feature_value`, `shap_value`, `base_value`, `explanation_scale`, `contribution_direction`, `rank`)
10. `batch_jobs` (`id`, `job_reference`, `filename`, `file_size_bytes`, `status`, `total_rows`, `processed_rows`, `failed_rows`, `created_by`, `error_summary`, `created_at`, `completed_at`)
11. `batch_records` (`id`, `batch_job_id`, `row_number`, `status`, `raw_payload_json`, `error_message`, `assessment_id`)
12. `drift_reports` (`id`, `model_version_id`, `reference_window`, `evaluation_window`, `sample_size`, `overall_psi`, `prediction_psi`, `missing_feature_rate`, `feature_drift_json`, `alert_triggered`, `alert_level`, `real_world_metrics_available`, `real_world_metrics_json`, `created_at`)
13. `review_notes` (`id`, `assessment_id`, `author_id`, `decision_recommendation`, `note_text`, `created_at`)
14. `audit_logs` (`id`, `actor_id`, `actor_email`, `action`, `resource_type`, `resource_id`, `ip_address`, `details_json`, `created_at`) — append-only; no update/delete endpoints exposed.
15. `application_settings` (`key`, `value_json`, `description`, `updated_by`, `updated_at`) — stores configurable risk thresholds (`low_risk_max`, `medium_risk_max`), drift PSI alert threshold, data retention days, and batch limits.

---

## 4. Machine Learning & Prediction Data Flow

```mermaid
flowchart TD
    D["Documented Credit Dataset (Train/Val/Test 70/15/15 Stratified)"] --> V["Schema & Leakage Validator"]
    V --> S["Stratified Split (Test Isolated Until Final Eval)"]
    S -->|Train Only| P["ColumnTransformer (Median Impute + RobustScaler + OneHotEncoder)"]
    P --> M1["Logistic Regression (L2 + Balanced)"]
    P --> M2["Random Forest (Tuned + Calibrated)"]
    P --> M3["XGBoost (Tuned + Calibrated)"]
    M1 & M2 & M3 --> EV["Validation Evaluation (ROC-AUC, PR-AUC, Brier, Calibration)"]
    EV --> CH["Champion Selection + Final Isolated Test Evaluation"]
    CH --> REG["Serialized Joblib Pipeline + SHA-256 Checksum + Model Registry"]
    REG --> INF["FastAPI Inference Service"]
    INF --> SHAP["SHAP Explainer (Scale-Verified Feature Contributions)"]
```

### Feature Contract (Strict Alignment Between Training & Inference)
All 12 applicant features are strictly defined in a shared JSON/Python feature contract (`ml/features/contract.py`) imported by both `ml/` and `backend/`:
1. `annual_income` (float > 0)
2. `employment_duration_years` (float >= 0)
3. `loan_amount` (float > 0)
4. `loan_tenure_months` (int, e.g. 6..360)
5. `interest_rate` (float, % e.g. 1..45)
6. `existing_debt` (float >= 0)
7. `debt_to_income_ratio` (float >= 0, validated/computed consistently)
8. `credit_utilization` (float 0..1)
9. `credit_history_years` (float >= 0)
10. `missed_payments_count` (int >= 0)
11. `previous_defaults_count` (int >= 0)
12. `loan_purpose` (categorical: `debt_consolidation`, `home_improvement`, `small_business`, `education`, `auto`, `medical`, `personal`)
13. `home_ownership` (categorical: `rent`, `mortgage`, `own`, `other`)

Derived model-time ratios (computed deterministically inside the scikit-learn pipeline from applicant inputs only — never post-outcome variables):
- `loan_to_income_ratio = loan_amount / max(annual_income, 1.0)`
- `monthly_installment_estimate` (standard amortization formula from `loan_amount`, `interest_rate`, `loan_tenure_months`)
- `payment_to_monthly_income = monthly_installment_estimate / max(annual_income / 12.0, 1.0)`

No protected personal identifiers (name, SSN, email, gender, race, age, zip code) are used as predictive features.
