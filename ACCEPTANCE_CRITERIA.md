# CreditIQ — Acceptance Criteria (v1.0.0)

## 1. Strict Technology & Compliance Criteria
- [ ] Zero `.ts` or `.tsx` files in `frontend/`. Only `.js` / `.jsx`.
- [ ] Zero hardcoded or fabricated metrics in dashboard, analytics, evaluation, or SHAP explanations.
- [ ] Zero automatic real-world lending decisions; educational decision-support disclaimer displayed in assessment results, UI footer/banner, and PDF reports.
- [ ] Zero hardcoded secrets or committed credentials.
- [ ] Public registration enforces `Risk Analyst` role only; privilege escalation blocked with `403`.

## 2. Backend & API Criteria
- [ ] All required `/api/v1/*` endpoints plus `/health`, `/ready`, `/metrics`, and OpenAPI `/docs` operational.
- [ ] Normalized PostgreSQL schema with Alembic migrations cleanly upgrading from empty DB.
- [ ] Consistent structured JSON error responses (`400`, `401`, `403`, `404`, `422`, `429`, `500`).
- [ ] Rate limiting, CORS, parameterized queries, upload size & extension checks, and log masking active.
- [ ] Audit log records created for auth, predictions, batch uploads, exports, role changes, model activations/rollbacks, and settings updates; no mutation endpoints for audit logs.

## 3. Machine Learning & Explainability Criteria
- [ ] Dataset schema validated, provenance/license documented, stratified `train/val/test` split with test isolated until final evaluation.
- [ ] Preprocessing and feature engineering fitted **only** on training data (zero data leakage).
- [ ] At least 3 models trained & compared (Logistic Regression, Random Forest, XGBoost) with calibration and real validation/test metrics.
- [ ] Champion model selected via documented criteria and registered with SHA-256 artifact checksum verified on load.
- [ ] Every prediction references exact `model_version_id` and stores actual SHAP contributions with explicit explanation scale.
- [ ] Drift monitoring computes real PSI on input features and predictions, and reports real-world performance as `unavailable` unless verified outcome labels exist.

## 4. Frontend Criteria
- [ ] Enterprise deep navy + emerald green aesthetic, light & dark mode, collapsible sidebar with all 12 navigation items, responsive desktop/mobile layout.
- [ ] Interactive Recharts visualizations, skeleton loaders, toast notifications, empty states, and error states across every page.
- [ ] Multi-step risk assessment form, interactive batch CSV upload & preview, portfolio analytics filters & export, SHAP waterfall visualization, model comparison & registry controls, drift monitoring, PDF/CSV report downloads, audit log viewer, and admin settings.

## 5. Quality, Testing & Documentation Criteria
- [ ] All backend, ML, and frontend automated tests pass on execution with zero skipped critical assertions.
- [ ] `npm run build` succeeds with zero errors.
- [ ] `README.md`, ADRs, troubleshooting guide, and `v1.0.0` release checklist complete and verified against actual files and test outputs.
