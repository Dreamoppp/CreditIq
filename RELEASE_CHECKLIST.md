# CreditIQ v1.0.0 — Release Checklist

- [x] **Technology Stack**: React + Vite (ES6+ `.js`/`.jsx` only, zero `.ts`/`.tsx`), Tailwind CSS, Recharts, Lucide React, Vitest; FastAPI, SQLAlchemy, Alembic, PyJWT, Bcrypt, Scikit-learn, XGBoost, SHAP, ReportLab, Prometheus, Grafana.
- [x] **Database & Migrations**: Normalized 15-table schema with Alembic migration (`initial_creditiq_schema`) verified from empty DB.
- [x] **Authentication & RBAC**: JWT access/refresh tokens, bcrypt password hashing, `Administrator` / `Risk Analyst` / `Auditor` enforcement, public signup locked to `Risk Analyst`.
- [x] **ML Pipeline & Evaluation**: Reproducible dataset with provenance/license, leakage-free `ColumnTransformer`, Logistic Regression / Random Forest / XGBoost trained & calibrated, champion selected on validation, isolated test evaluation completed, SHAP explanations in probability space.
- [x] **Observability & Governance**: `/health`, `/ready`, `/metrics` (Prometheus), Grafana dashboard JSON provisioned, PSI drift monitoring, PDF/CSV exports, immutable audit logs, sensitive log masking.
- [x] **Verification Gates**: Execute full `pytest ml/tests backend/tests -v`, `npm test`, and `npm run build` after final edits with zero failures.
- [x] **Git Hygiene**: Clean commit history, `.env` excluded via `.gitignore`, zero hardcoded secrets.
