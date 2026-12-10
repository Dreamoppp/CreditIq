from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.governance import AuditLog


def record_audit_event(
    db: Session,
    *,
    actor_id: Optional[int],
    actor_email: str,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
    commit: bool = False,
) -> AuditLog:
    """Append an immutable audit log entry."""
    entry = AuditLog(
        actor_id=actor_id,
        actor_email=actor_email,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        ip_address=ip_address,
        details_json=details or {},
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    else:
        db.flush()
    return entry
