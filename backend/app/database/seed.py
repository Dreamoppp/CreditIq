from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR
from app.models.auth import Role
from app.models.governance import ApplicationSetting


DEFAULT_ROLES = [
    (ROLE_ADMIN, "Full platform governance, model lifecycle control, user/role management, and configuration."),
    (ROLE_ANALYST, "Run applicant risk assessments, batch CSV scoring, portfolio analytics, and review notes."),
    (ROLE_AUDITOR, "Read-only governance access to assessments, reports, model registry, drift, and audit logs."),
]

DEFAULT_SETTINGS = [
    (
        "risk_thresholds",
        {"low_risk_max": 0.25, "medium_risk_max": 0.60},
        "Configurable probability of default cutoffs separating Low, Medium, and High risk categories.",
    ),
    (
        "drift_thresholds",
        {"psi_warning": 0.10, "psi_critical": 0.25, "missing_rate_alert": 0.05},
        "Population Stability Index (PSI) and missing feature thresholds for automated drift alerts.",
    ),
    (
        "retention_policy",
        {"assessment_retention_days": 365, "batch_retention_days": 180, "audit_retention_days": 1825},
        "Configurable data retention windows for assessments, batch jobs, and immutable audit logs.",
    ),
    (
        "batch_limits",
        {"max_file_size_mb": 5, "max_rows": 5000},
        "Upload guardrails for batch CSV credit risk scoring.",
    ),
]


def seed_roles_and_settings(db: Session) -> None:
    for role_name, desc in DEFAULT_ROLES:
        exists = db.scalar(select(Role).where(Role.name == role_name))
        if exists is None:
            db.add(Role(name=role_name, description=desc))

    for key, val, desc in DEFAULT_SETTINGS:
        exists = db.scalar(select(ApplicationSetting).where(ApplicationSetting.key == key))
        if exists is None:
            db.add(ApplicationSetting(key=key, value_json=val, description=desc))

    db.commit()
