# CreditIQ — AI-Powered Credit Risk & Financial Analytics Platform

> **Educational Decision-Support Disclaimer:** CreditIQ is an educational credit risk analytics platform built on public/synthetic credit datasets. It does **not** make autonomous real-world lending approvals or rejections, and every prediction surfaces human review status, model version lineage, SHAP attributions, and explicit limitations disclosures.

---

## 1. Project Overview & Key Capabilities

CreditIQ is an end-to-end, production-style machine learning and financial analytics platform spanning 12 integrated modules:

1. **Authentication & RBAC (`Administrator`, `Risk Analyst`, `Auditor`)**: Bcrypt password hashing, JWT access & refresh tokens, protected React routes, profile management, and privilege-escalation prevention on public signup.
2. **Executive Dashboard**: Database-backed KPIs (total assessments, average predicted PD, tier counts, assessed loan exposure, monthly trends, active model version, system health) with date & risk filters.
3. **Applicant Risk Assessment**: Multi-step assessment wizard aligned strictly with the trained model feature schema, deterministic financial ratios, configurable risk thresholds, SHAP waterfall drivers, and human review status.
4. **Reproducible ML Pipeline**: Deterministic benchmark dataset (`n=6000`) with explicit provenance & CC0-1.0 license, schema validation, EDA figures, leakage-free `ColumnTransformer` preprocessing, hyperparameter tuning, probability calibration, and SHA-256 artifact checksums.
5. **Model Evaluation & Comparison**: Interactive comparison of Logistic Regression, Random Forest (Calibrated), and XGBoost (Calibrated) across Validation and Isolated Test splits with Accuracy, Precision, Recall, F1, ROC-AUC, PR-AUC, Brier Score, Confusion Matrix, ROC, PR, and Calibration curves.
6. **Explainable AI (SHAP)**: Global Shapley feature importance and per-applicant grouped probability-space SHAP waterfall explanations with explicit scale identification and narrative summaries.
7. **Batch Risk Prediction**: CSV upload with size/extension guardrails, schema preview, invalid-row diagnostics, asynchronous background scoring, progress polling, failed-row CSV export, and scored CSV download.
8. **Portfolio Analytics**: Exposure by risk tier, income/DTI/loan/PD distributions, purpose segmentation, HHI concentration metrics, sortable/paginated table, CSV export, and strict separation of predicted PD vs. observed historical outcomes.
9. **Model Registry**: Versioned model catalog, SHA-256 verification on inference load, champion/challenger status, and administrator-controlled activation and rollback.
10. **Model & Drift Monitoring**: Feature-level & prediction Population Stability Index (PSI), missing feature rate, latency/request Prometheus metrics, Grafana dashboard provisioning, and outcome-verified performance gating.
11. **Assessment History & Reports**: Searchable/filterable/paginated history, human review notes, observed outcome tagging, CSV export, and ReportLab PDF assessment dossiers.
12. **Administration & Audit Logs**: User/role provisioning, configurable risk/drift thresholds, and append-only audit logs with sensitive-data log masking.

---

## 2. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite, **JavaScript (ES6+) & JSX only (zero TypeScript)**, Tailwind CSS, React Router, Axios, Recharts, Lucide React, Vitest |
| **Backend** | Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, PostgreSQL, Redis (with in-memory fallback), PyJWT, Bcrypt, ReportLab |
| **Machine Learning** | Scikit-learn, XGBoost, Logistic Regression, Random Forest, SHAP, Pandas, NumPy, Joblib, Matplotlib, Seaborn |
| **Infrastructure** | Docker, Docker Compose, Prometheus, Grafana, GitHub Actions, Pytest |

---

## 3. System Architecture & Diagrams

### Platform Architecture
```mermaid
flowchart LR
    U["React + Vite Frontend (JS/JSX)"] -->|REST JSON + JWT| API["FastAPI Backend (/api/v1)"]
    API -->|RBAC & Rate Limiter| MW["Security Middleware"]
    API -->|ORM + Transactions| DB["PostgreSQL / SQLite"]
    API -->|Rate Limit / Cache| RD["Redis (Graceful Fallback)"]
    API -->|Verified Inference + SHAP| ML["Joblib ML Bundles"]
    API -->|/metrics| PROM["Prometheus"]
    PROM --> GRAF["Grafana"]
```

### Entity Relationship Diagram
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

### ML Pipeline & Prediction Data Flow
```mermaid
flowchart TD
    D["CreditIQ Benchmark Dataset v1.0.0 (n=6000)"] --> V["Schema & Leakage Validator"]
    V --> S["Stratified Split (70% Train / 15% Val / 15% Isolated Test)"]
    S -->|Train Only| P["ColumnTransformer (Median Impute + RobustScaler + OneHotEncoder)"]
    P --> C["LogReg / Calibrated RF / Calibrated XGBoost"]
    C --> VAL["Validation Selection (ROC-AUC + PR-AUC + Brier)"]
    VAL --> TEST["Final Isolated Test Evaluation + Global SHAP"]
    TEST --> REG["Joblib Bundle + SHA-256 Manifest"]
    REG --> INF["POST /api/v1/predictions -> SHAP Waterfall + DB Persistence"]
```

---

## 4. Actual Model Evaluation Results

Trained on `CreditIQ Benchmark Credit Risk Dataset v1.0.0` (`6,000` records; `7.45%` default rate; stratified `4,199` train / `901` validation / `900` isolated test):

| Model | Status | Val ROC-AUC | Test ROC-AUC | Test PR-AUC | Test Brier | Test Accuracy | Test Precision | Test Recall | Test F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Logistic Regression** | **Champion** | **0.7807** | **0.7621** | **0.3022** | **0.0614** | 0.9267 | 0.5333 | 0.1194 | 0.1951 |
| **XGBoost (Calibrated)** | Challenger | 0.7792 | 0.7509 | 0.2423 | 0.0631 | 0.9244 | 0.4286 | 0.0448 | 0.0811 |
| **Random Forest (Calibrated)** | Challenger | 0.7677 | 0.7378 | 0.2523 | 0.0627 | 0.9244 | 0.4286 | 0.0448 | 0.0811 |

Generated diagnostic plots in `ml/artifacts/figures/`:
- [eda_class_distribution.png](file:///c:/Users/ZNC%20SYSTEMS/Desktop/CreditIq/ml/artifacts/figures/eda_class_distribution.png)
- [eda_correlation_heatmap.png](file:///c:/Users/ZNC%20SYSTEMS/Desktop/CreditIq/ml/artifacts/figures/eda_correlation_heatmap.png)
- [eda_default_by_purpose.png](file:///c:/Users/ZNC%20SYSTEMS/Desktop/CreditIq/ml/artifacts/figures/eda_default_by_purpose.png)
- [model_roc_comparison.png](file:///c:/Users/ZNC%20SYSTEMS/Desktop/CreditIq/ml/artifacts/figures/model_roc_comparison.png)
- [model_calibration_comparison.png](file:///c:/Users/ZNC%20SYSTEMS/Desktop/CreditIq/ml/artifacts/figures/model_calibration_comparison.png)

---

## 5. Local Installation & Startup (Windows PowerShell)

### 1. Environment Configuration
```powershell
Copy-Item .env.example .env
# Edit .env with your JWT secrets, database URL, and desired service ports
```

### 2. Python Virtual Environment & ML Training
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# Train & calibrate models, run EDA, and write registry manifest + SHA-256 checksums
$env:PYTHONPATH = "."
.\.venv\Scripts\python.exe -m ml.training.train
```

### 3. Database Migration & Seeding
```powershell
Set-Location backend
$env:PYTHONPATH = "..;."
..\.venv\Scripts\alembic.exe upgrade head
Set-Location ..

# Optional: set SEED_ADMIN_EMAIL & SEED_ADMIN_PASSWORD in environment before seeding admin
.\.venv\Scripts\python.exe scripts\seed_admin.py
```

### 4. Run Backend & Frontend Locally
```powershell
# Terminal 1 — FastAPI Backend (default port 8010 to avoid conflicts)
Set-Location backend
$env:PYTHONPATH = "..;."
..\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8010

# Terminal 2 — React + Vite Frontend (default port 5180)
Set-Location frontend
npm install
npm run dev
```

### 5. Docker Compose Startup (Full Stack + Prometheus + Grafana)
```powershell
docker compose up --build -d
```
Default Docker host ports (all configurable in `.env`):
- Frontend: `http://localhost:5180`
- Backend API & Swagger OpenAPI: `http://localhost:8010/docs`
- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3001`

---

## 6. REST API Endpoints

OpenAPI specification is auto-generated at `/docs` and `/openapi.json`.

- **System**: `GET /health`, `GET /ready`, `GET /metrics`
- **Auth**: `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `GET/PATCH /api/v1/auth/me`
- **Users (Admin)**: `GET/POST /api/v1/users`, `PATCH /api/v1/users/{id}/role`, `PATCH /api/v1/users/{id}/status`
- **Predictions**: `POST/GET /api/v1/predictions`, `GET /api/v1/predictions/{id}`, `GET /api/v1/predictions/{id}/explanation`, `POST /api/v1/predictions/{id}/notes`, `PATCH /api/v1/predictions/{id}/outcome`, `GET /api/v1/predictions/export/csv`
- **Batches**: `POST /api/v1/batches/preview`, `POST/GET /api/v1/batches`, `GET /api/v1/batches/{id}`, `GET /api/v1/batches/{id}/download`, `GET /api/v1/batches/{id}/errors`
- **Analytics**: `GET /api/v1/dashboard/overview`, `GET /api/v1/analytics/portfolio`, `GET /api/v1/analytics/portfolio/export`
- **Models**: `GET /api/v1/models`, `GET /api/v1/models/{id}/metrics`, `POST /api/v1/models/{id}/activate`, `POST /api/v1/models/{id}/rollback`
- **Monitoring & Reports**: `GET /api/v1/monitoring/drift`, `POST /api/v1/monitoring/drift/run`, `GET /api/v1/reports/{id}`
- **Governance**: `GET /api/v1/audit-logs`, `GET /api/v1/settings`, `PATCH /api/v1/settings/{key}`

---

## 7. Security, Responsible AI & Testing

- **Security**: Bcrypt password hashing, signed JWT access/refresh tokens, RBAC guards, Pydantic input validation, parameterized SQLAlchemy ORM queries, file extension/size checks on CSV uploads, SHA-256 verification of `.joblib` artifacts before load, sliding-window rate limiting, and sensitive-data masking in logs.
- **Responsible AI**: Personal identifiers and protected demographic attributes are excluded from the feature contract. Real-world model performance is reported as `unavailable` unless verified post-origination outcome labels (`n >= 20` with both classes) are recorded.

### Running Tests
```powershell
# ML + Backend API & Security tests
$env:PYTHONPATH = ".;backend"
.\.venv\Scripts\pytest.exe ml\tests backend\tests -v

# Frontend Vitest + Production Build
Set-Location frontend
npm test
npm run build
```

---

## 8. Additional Documentation
- [PROJECT_PLAN.md](file:///c:/Users/ZNC%20SYSTEMS/Desktop/CreditIq/PROJECT_PLAN.md)
- [ARCHITECTURE.md](file:///c:/Users/ZNC%20SYSTEMS/Desktop/CreditIq/ARCHITECTURE.md)
- [IMPLEMENTATION_ROADMAP.md](file:///c:/Users/ZNC%20SYSTEMS/Desktop/CreditIq/IMPLEMENTATION_ROADMAP.md)
- [ACCEPTANCE_CRITERIA.md](file:///c:/Users/ZNC%20SYSTEMS/Desktop/CreditIq/ACCEPTANCE_CRITERIA.md)
- [ADR.md](file:///c:/Users/ZNC%20SYSTEMS/Desktop/CreditIq/docs/ADR.md)
- [TROUBLESHOOTING.md](file:///c:/Users/ZNC%20SYSTEMS/Desktop/CreditIq/docs/TROUBLESHOOTING.md)
- [RELEASE_CHECKLIST.md](file:///c:/Users/ZNC%20SYSTEMS/Desktop/CreditIq/RELEASE_CHECKLIST.md)
