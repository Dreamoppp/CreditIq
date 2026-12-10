import io
from pathlib import Path

from app.core.logging import mask_sensitive_text
from app.models.ml import ModelVersion


def _login(client, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_health_ready_and_metrics(test_client):
    client, _ = test_client
    assert client.get("/health").status_code == 200
    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["active_model_ready"] is True

    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "creditiq_http_requests_total" in metrics.text


def test_auth_registration_rbac_and_refresh(test_client):
    client, _ = test_client

    # Privilege escalation blocked on public signup
    esc = client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@creditiq.io",
            "full_name": "Privilege Escalator",
            "password": "Password123!",
            "role": "Administrator",
        },
    )
    assert esc.status_code == 403

    # Valid public registration defaults to Risk Analyst
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "analyst@creditiq.io",
            "full_name": "Risk Analyst One",
            "password": "AnalystPass123!",
        },
    )
    assert reg.status_code == 201
    analyst_tokens = reg.json()
    assert analyst_tokens["user"]["role"] == "Risk Analyst"

    # Invalid login rejected
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@creditiq.io", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Refresh token issues new tokens
    ref = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": analyst_tokens["refresh_token"]},
    )
    assert ref.status_code == 200
    assert ref.json()["access_token"]

    # RBAC checks: Analyst cannot list users or view audit logs or update settings
    a_hdr = _auth_header(analyst_tokens["access_token"])
    assert client.get("/api/v1/users", headers=a_hdr).status_code == 403
    assert client.get("/api/v1/audit-logs", headers=a_hdr).status_code == 403
    assert client.patch(
        "/api/v1/settings/risk_thresholds",
        headers=a_hdr,
        json={"value": {"low_risk_max": 0.2, "medium_risk_max": 0.5}},
    ).status_code == 403

    # Auditor cannot create predictions, but CAN read audit logs
    auditor_tokens = _login(client, "auditor@creditiq.io", "AuditorPass123!")
    aud_hdr = _auth_header(auditor_tokens["access_token"])
    assert client.get("/api/v1/audit-logs", headers=aud_hdr).status_code == 200
    assert client.post(
        "/api/v1/predictions",
        headers=aud_hdr,
        json={
            "annual_income": 70000,
            "loan_amount": 15000,
            "loan_tenure_months": 36,
            "interest_rate": 10.5,
            "existing_debt": 8000,
            "credit_history_years": 7.0,
            "missed_payments_count": 0,
            "previous_defaults_count": 0,
            "loan_purpose": "debt_consolidation",
            "home_ownership": "rent",
        },
    ).status_code == 403


def test_prediction_shap_history_pdf_and_registry(test_client):
    client, SessionFactory = test_client
    analyst_tokens = _login(client, "analyst@creditiq.io", "AnalystPass123!")
    admin_tokens = _login(client, "admin@creditiq.io", "AdminPass123!")
    a_hdr = _auth_header(analyst_tokens["access_token"])
    adm_hdr = _auth_header(admin_tokens["access_token"])

    # Invalid input -> 422
    bad = client.post(
        "/api/v1/predictions",
        headers=a_hdr,
        json={
            "annual_income": -5000,
            "loan_amount": 15000,
            "loan_tenure_months": 36,
            "interest_rate": 10.5,
            "existing_debt": 8000,
            "credit_history_years": 7.0,
            "missed_payments_count": 0,
            "previous_defaults_count": 0,
            "loan_purpose": "invalid_purpose",
        },
    )
    assert bad.status_code == 422

    # Valid prediction with optional missing fields (tests imputation)
    pred = client.post(
        "/api/v1/predictions",
        headers=a_hdr,
        json={
            "external_ref": "TEST-APP-01",
            "annual_income": 65000,
            "loan_amount": 20000,
            "loan_tenure_months": 36,
            "interest_rate": 13.5,
            "existing_debt": 12000,
            "credit_history_years": 6.0,
            "missed_payments_count": 1,
            "previous_defaults_count": 0,
            "loan_purpose": "debt_consolidation",
            "home_ownership": "rent",
        },
    )
    assert pred.status_code == 201, pred.text
    p_data = pred.json()
    assert 0.0 <= p_data["default_probability"] <= 1.0
    assert p_data["risk_category"] in {"Low", "Medium", "High"}
    assert len(p_data["top_risk_factors"]) == 5
    assert "Educational Decision-Support" in p_data["educational_disclaimer"]
    aid = p_data["assessment_id"]

    # Explanation endpoint
    exp = client.get(f"/api/v1/predictions/{aid}/explanation", headers=a_hdr)
    assert exp.status_code == 200
    assert len(exp.json()["contributions"]) >= 5

    # Human review note
    note = client.post(
        f"/api/v1/predictions/{aid}/notes",
        headers=a_hdr,
        json={"decision_recommendation": "reviewed_low_concern", "note_text": "Verified stable income."},
    )
    assert note.status_code == 201

    # PDF Report generation
    pdf = client.get(f"/api/v1/reports/{aid}", headers=a_hdr)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content[:4] == b"%PDF"

    # Model Registry activation & rollback by Admin
    models_res = client.get("/api/v1/models", headers=adm_hdr)
    assert models_res.status_code == 200
    models = models_res.json()
    assert len(models) >= 3
    challenger = next(m for m in models if not m["is_active"])
    champion = next(m for m in models if m["is_active"])

    act = client.post(f"/api/v1/models/{challenger['id']}/activate", headers=adm_hdr)
    assert act.status_code == 200
    assert act.json()["active_model"]["id"] == challenger["id"]

    rb = client.post(f"/api/v1/models/{champion['id']}/rollback", headers=adm_hdr)
    assert rb.status_code == 200
    assert rb.json()["active_model"]["id"] == champion["id"]

    # Artifact checksum tampering detection -> 503
    db = SessionFactory()
    try:
        mv = db.query(ModelVersion).filter(ModelVersion.is_active.is_(True)).one()
        orig_sha = mv.artifact_checksum_sha256
        mv.artifact_checksum_sha256 = "0" * 64
        db.commit()
        from app.services.model_registry_service import clear_model_cache
        clear_model_cache()
        tampered = client.post(
            "/api/v1/predictions",
            headers=a_hdr,
            json={
                "annual_income": 65000,
                "loan_amount": 20000,
                "loan_tenure_months": 36,
                "interest_rate": 13.5,
                "existing_debt": 12000,
                "credit_history_years": 6.0,
                "missed_payments_count": 1,
                "previous_defaults_count": 0,
                "loan_purpose": "debt_consolidation",
                "home_ownership": "rent",
            },
        )
        assert tampered.status_code == 503
        mv.artifact_checksum_sha256 = orig_sha
        db.commit()
        clear_model_cache()
    finally:
        db.close()


def test_batch_portfolio_drift_and_audit(test_client):
    client, _ = test_client
    analyst_tokens = _login(client, "analyst@creditiq.io", "AnalystPass123!")
    admin_tokens = _login(client, "admin@creditiq.io", "AdminPass123!")
    a_hdr = _auth_header(analyst_tokens["access_token"])
    adm_hdr = _auth_header(admin_tokens["access_token"])

    # Invalid file extension rejected
    bad_file = client.post(
        "/api/v1/batches",
        headers=a_hdr,
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_file.status_code == 400

    # Valid CSV with 5 valid rows + 1 invalid row
    csv_text = (
        "external_ref,annual_income,employment_duration_years,loan_amount,loan_tenure_months,interest_rate,existing_debt,debt_to_income_ratio,credit_utilization,credit_history_years,missed_payments_count,previous_defaults_count,loan_purpose,home_ownership\n"
        "B-1,85000,5,15000,36,8.5,10000,0.20,0.22,10,0,0,debt_consolidation,mortgage\n"
        "B-2,42000,2,12000,36,16.5,14000,0.45,0.72,4,2,0,personal,rent\n"
        "B-3,110000,9,30000,60,9.2,18000,0.22,0.18,14,0,0,home_improvement,own\n"
        "B-4,36000,1,10000,24,22.0,15000,0.62,0.88,2,3,1,small_business,rent\n"
        "B-5,64000,4,18000,48,12.4,11000,0.31,0.44,7,1,0,auto,mortgage\n"
        "B-BAD,-500,1,10000,36,10.0,1000,0.2,0.3,5,0,0,debt_consolidation,rent\n"
    )
    preview = client.post(
        "/api/v1/batches/preview",
        headers=a_hdr,
        files={"file": ("test_batch.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert preview.status_code == 200
    assert preview.json()["valid_rows"] == 5
    assert preview.json()["invalid_rows"] == 1

    upload = client.post(
        "/api/v1/batches",
        headers=a_hdr,
        files={"file": ("test_batch.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert upload.status_code == 202
    job_id = upload.json()["id"]

    detail = client.get(f"/api/v1/batches/{job_id}", headers=a_hdr)
    assert detail.status_code == 200
    assert detail.json()["job"]["processed_rows"] == 5
    assert detail.json()["job"]["failed_rows"] == 1

    dl_ok = client.get(f"/api/v1/batches/{job_id}/download", headers=a_hdr)
    assert dl_ok.status_code == 200
    assert "default_probability" in dl_ok.text

    dl_err = client.get(f"/api/v1/batches/{job_id}/errors", headers=a_hdr)
    assert dl_err.status_code == 200
    assert "B-BAD" in dl_err.text

    # Dashboard & Portfolio reflect real DB count (>= 6 total assessments)
    ov = client.get("/api/v1/dashboard/overview", headers=a_hdr)
    assert ov.status_code == 200
    assert ov.json()["kpis"]["total_assessments"] >= 6

    port = client.get("/api/v1/analytics/portfolio", headers=a_hdr)
    assert port.status_code == 200
    assert port.json()["summary"]["observed_historical_default_rate"] is None

    # Drift monitoring (>= 5 assessments -> computes real PSI; <20 labeled -> real-world unavailable)
    drift = client.post("/api/v1/monitoring/drift/run", headers=a_hdr)
    assert drift.status_code == 201
    assert drift.json()["real_world_metrics_available"] is False
    assert "unavailable" in drift.json()["real_world_status_message"].lower()

    # Audit logs verified
    logs = client.get("/api/v1/audit-logs", headers=adm_hdr)
    assert logs.status_code == 200
    actions = {item["action"] for item in logs.json()["items"]}
    assert "auth.login" in actions
    assert "assessment.created" in actions
    assert "batch.uploaded" in actions

    # Sensitive log masking check
    masked = mask_sensitive_text('Authorization: Bearer eyJhbGciOi.test.token email=analyst@creditiq.io password="secret123"')
    assert "eyJhbGciOi" not in masked
    assert "analyst@creditiq.io" not in masked
    assert "secret123" not in masked
