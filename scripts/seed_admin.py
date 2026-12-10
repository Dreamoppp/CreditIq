"""Bootstrap script to initialize roles, settings, sync ML models, and provision initial accounts from env vars."""

import os
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select

from app.core.security import ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR, hash_password
from app.database.base import Base
from app.database.seed import seed_roles_and_settings
from app.database.session import SessionLocal, engine
from app.models.auth import Role, User
from app.services.model_registry_service import sync_manifest_to_db


def upsert_user(db, email: str, full_name: str, password: str, role_name: str) -> User:
    existing = db.scalar(select(User).where(User.email == email.lower()))
    if existing is not None:
        return existing
    role = db.scalar(select(Role).where(Role.name == role_name))
    if role is None:
        raise RuntimeError(f"Role {role_name} not found.")
    user = User(
        email=email.lower(),
        full_name=full_name,
        hashed_password=hash_password(password),
        role_id=role.id,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_roles_and_settings(db)
        synced = sync_manifest_to_db(db)
        admin_email = os.getenv("SEED_ADMIN_EMAIL")
        admin_pw = os.getenv("SEED_ADMIN_PASSWORD")
        if admin_email and admin_pw:
            upsert_user(db, admin_email, "CreditIQ Administrator", admin_pw, ROLE_ADMIN)
            print(f"Seeded Administrator: {admin_email}")
        else:
            print("SEED_ADMIN_EMAIL/SEED_ADMIN_PASSWORD not set; skipped admin user provisioning.")
        print(f"Roles/settings seeded. Models synced from manifest: {synced}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
