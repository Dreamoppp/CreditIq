# CreditIQ — Master Project Plan

## 1. Executive Summary
**CreditIQ** is an enterprise-grade, AI-powered credit risk and financial analytics platform designed as an **educational credit risk decision-support system**. It processes applicant financial profiles, estimates probability of loan default using calibrated machine learning models, surfaces transparent SHAP-based feature explanations, supports bulk CSV scoring, tracks portfolio exposure, manages versioned model lifecycles, and monitors feature/prediction drift with Prometheus and Grafana observability.

> **Important Responsible AI Notice:** CreditIQ is strictly an educational decision-support platform using public or reproducible synthetic credit datasets. It does **not** make automated real-world lending approvals or rejections, and every prediction includes human-review status tracking, model version lineage, and explicit limitations disclosures.

---

## 2. Environment Inspection Findings (Phase 0)
Inspected on `c:\Users\ZNC SYSTEMS\Desktop\CreditIq`:
- **OS:** Windows (PowerShell 5.1)
- **Disk Space:** ~76.3 GB free on `C:`
- **Git:** `git version 2.56.0.windows.2` (workspace initialized fresh)
- **Python:** `Python 3.13.2` (`fastapi`, `uvicorn`, `SQLAlchemy`, `alembic`, `pydantic`, `psycopg2-binary`, `PyJWT`, `bcrypt`, `scikit-learn`, `xgboost`, `pandas`, `numpy`, `joblib`, `prometheus_client`, `pytest`, `httpx` present globally; isolated `.venv` will hold all project dependencies cleanly including `shap`, `matplotlib`, `seaborn`, `reportlab`, `redis`)
- **Node.js / npm:** `Node v24.20.0`, `npm 11.19.0`
- **Local Services & Port Allocation:**
  - Port `5432`: Existing local `postgresql-x64-18` service running
  - Port `8000` & `5173`: Currently occupied by unrelated local processes
  - **Mitigation:** All CreditIQ service ports are configurable via `.env`. Default local development ports are `8010` (Backend API) and `5180` (Frontend Vite), while Docker Compose exposes configurable host ports (`5433` Postgres, `6380` Redis, `8010` Backend, `5180` Frontend, `9090` Prometheus, `3001` Grafana) to avoid conflicts.
- **Docker:** Not installed in the current host environment (`docker` not found). Production Dockerfiles, `docker-compose.yml`, Prometheus, and Grafana configurations are authored cleanly and validated, while local development and automated test suites execute directly on Windows (supporting PostgreSQL or isolated SQLite for unit/integration tests and Redis with graceful in-memory fallback when Redis daemon is absent).

---

## 3. Technology Stack Compliance
- **Frontend:** React.js + Vite, JavaScript (ES6+) + JSX (**strictly zero `.ts`/`.tsx` files**), Tailwind CSS, React Router, Axios, Recharts, Lucide React, Vitest.
- **Backend:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, PostgreSQL, Redis, PyJWT + bcrypt, ReportLab (PDF generation), Prometheus Client.
- **Machine Learning:** Scikit-learn, XGBoost, Logistic Regression, Random Forest, SHAP, Pandas, NumPy, Joblib, Matplotlib & Seaborn (offline EDA/evaluation figures).
- **Infrastructure & CI/CD:** Docker, Docker Compose, Prometheus, Grafana, GitHub Actions, Pytest, Vitest.

---

## 4. Core Functional Modules
1. **Authentication & RBAC:** JWT access + refresh tokens, bcrypt password hashing, roles (`Administrator`, `Risk Analyst`, `Auditor`), public signup locked to `Risk Analyst` (no self-elevation), protected routes, profile management.
2. **Executive Dashboard:** Real database-backed KPIs (total assessments, average PD, risk tier counts, assessed loan exposure, monthly trends, recent assessments, active model version, live health/readiness).
3. **Applicant Risk Assessment:** Multi-step assessment form strictly aligned with the training feature schema, backend validation, configurable risk thresholds, financial ratios, model lineage, human review status.
4. **Reproducible ML Pipeline:** Public/reproducible credit dataset (German Credit / documented synthetic CreditIQ benchmark with explicit provenance & license), leakage-free CV splits, EDA plots, preprocessing `ColumnTransformer`, Logistic Regression / Random Forest / XGBoost training + tuning + calibration (`CalibratedClassifierCV`), artifact checksums, model registration.
5. **Model Evaluation:** Accuracy, Precision, Recall, F1, ROC-AUC, PR-AUC, Brier Score, Confusion Matrix, ROC/PR/Calibration curves, champion selection on validation set, isolated test set evaluation.
6. **Explainable AI (SHAP):** Global feature importance + per-prediction SHAP values, scale disclosure (log-odds vs probability space), top 5 drivers, waterfall chart data, human-readable summaries.
7. **Batch Risk Prediction:** CSV upload with size limits, schema validation, preview, invalid row diagnostics, async background processing, progress tracking, failed row export, downloadable scored CSV, batch history.
8. **Portfolio Analytics:** Risk tier breakdown, exposure by risk tier, income/DTI/loan/PD distributions, monthly trends, purpose segmentation, concentration metrics, sortable/paginated table, CSV export, clear separation of predicted PD vs observed labels.
9. **Model Registry:** Versioned model catalog, algorithm, dataset version, schema hash, evaluation metrics, SHA-256 artifact checksum, champion/challenger status, activation history, admin rollback.
10. **Model Monitoring:** Input PSI drift detection, prediction distribution drift, missing feature rate, latency/volume/error Prometheus metrics, Grafana dashboards, conditional real-world performance (only when verified outcome labels exist).
11. **Assessment History & Reports:** Searchable/filterable/paginated history, review notes workflow, CSV export, PDF assessment reports with SHAP explanations and educational-use disclaimer.
12. **Administration & Audit Logs:** User/role management, configurable risk thresholds, retention & system settings, immutable audit logs for auth, assessments, batches, exports, role/model/config changes.

---

## 5. Non-Negotiable Engineering Rules
- Zero TypeScript files anywhere in `frontend/`.
- Zero hardcoded or fabricated dashboard numbers, model metrics, or SHAP explanations.
- Zero automatic lending approval/rejection logic; educational decision-support framing enforced across UI, API, and PDF reports.
- Strict separation of test holdout data until final evaluation; zero preprocessing leakage.
- No secrets committed to Git; environment-based configuration via `.env.example`.
