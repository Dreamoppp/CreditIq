# CreditIQ — Implementation Roadmap

| Phase | Scope | Primary Deliverables | Exit Gate / Tests |
|---|---|---|---|
| **Phase 0** | Environment & Architecture | `PROJECT_PLAN.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_ROADMAP.md`, `ACCEPTANCE_CRITERIA.md`, Git init | Workspace & ports verified |
| **Phase 1** | Scaffolding & Infrastructure | Monorepo folders, `.env.example`, `.gitignore`, `docker-compose.yml`, Dockerfiles, Prometheus/Grafana configs, Python `.venv`, Vite JS scaffold | Config syntax & health skeleton |
| **Phase 2** | Database & Migrations | 15 normalized SQLAlchemy models, Alembic config + initial migration, seed script | Schema creation & CRUD tests |
| **Phase 3** | Auth & RBAC | Password hashing, JWT access/refresh, `/auth/*`, RBAC dependencies, role guard, user management | Auth & RBAC security tests |
| **Phase 4** | Dataset & EDA | Reproducible documented credit dataset generator/loader with provenance, schema validation, EDA figures | Dataset integrity & split tests |
| **Phase 5** | ML Pipeline & Training | Leakage-free `ColumnTransformer`, LogReg/RF/XGBoost training, tuning, calibration, artifact serialization + SHA-256 | Preprocessing & artifact tests |
| **Phase 6** | Evaluation & SHAP | Validation + isolated test evaluation, ROC/PR/Calibration curves, champion selection, SHAP explainer | Metric & SHAP consistency tests |
| **Phase 7** | Prediction & Model Registry | `POST/GET /api/v1/predictions`, `GET .../explanation`, `GET/POST /api/v1/models/*` (activate/rollback), checksum verify | Prediction & registry API tests |
| **Phase 8** | Batch & Portfolio Analytics | `POST/GET /api/v1/batches`, CSV schema validation, async worker, failed-row report, `GET /api/v1/analytics/portfolio`, dashboard overview | Batch & analytics API tests |
| **Phase 9** | Complete React Frontend | Pure JS/JSX app: light/dark theme, collapsible sidebar, all 12 modules, Recharts, forms, error/empty/loading states | Vitest component & routing tests + `vite build` |
| **Phase 10** | Drift, Prometheus & Grafana | PSI & prediction drift service, `GET /api/v1/monitoring/drift`, `/metrics`, Grafana JSON dashboard | Drift & metrics endpoint tests |
| **Phase 11** | Reports, Security & Audit | PDF report generation (ReportLab + SHAP), review notes, immutable audit logs, rate limiting, PII log masking, admin settings | Security, PDF, audit tests |
| **Phase 12** | Integration & CI/CD | End-to-end workflow tests, GitHub Actions CI workflow (`.github/workflows/ci.yml`), security/secret checks | Full Pytest + Vitest + Build green |
| **Phase 13** | Documentation & Release | Comprehensive `README.md`, ADRs, troubleshooting guide, release checklist `v1.0.0`, live verification | Clean git status & release tag ready |
