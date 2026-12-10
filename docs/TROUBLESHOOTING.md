# CreditIQ — Troubleshooting Guide

## 1. Port Already in Use (`8000`, `5173`, `5432`, `6379`)
- CreditIQ defaults local development ports to `8010` (Backend) and `5180` (Frontend), and Docker Compose host ports to `5433` (Postgres), `6380` (Redis), `9090` (Prometheus), and `3001` (Grafana).
- Adjust `.env` values (`BACKEND_PORT`, `FRONTEND_PORT`, `VITE_API_BASE_URL`, `CORS_ORIGINS`) if another service occupies those ports.

## 2. `503 Model artifact file missing` or `checksum mismatch`
- Ensure the ML training pipeline has been executed:
  ```powershell
  $env:PYTHONPATH="."; .\.venv\Scripts\python.exe -m ml.training.train
  ```
- Confirm `ml/artifacts/registry_manifest.json` and `ml/artifacts/models/*.joblib` exist and re-run `scripts/seed_admin.py` if the database was reset.

## 3. `422 Unprocessable Entity` on Email Validation (`.local` domains)
- `email-validator` rejects reserved special-use TLDs such as `.local` in Pydantic `EmailStr` validation. Use standard domain names such as `admin@creditiq.io` or `analyst@example.com`.

## 4. `Real-world model performance unavailable` in Drift Monitoring
- This is intentional Responsible AI behavior: CreditIQ refuses to fabricate live accuracy/AUC metrics when fewer than 20 scored assessments have verified `observed_default_label` outcomes recorded.

## 5. Alembic Migration Errors on Re-run
- Always run migrations from the `backend/` directory with `PYTHONPATH="..;."`:
  ```powershell
  Set-Location backend
  $env:PYTHONPATH="..;."
  ..\.venv\Scripts\alembic.exe upgrade head
  ```
