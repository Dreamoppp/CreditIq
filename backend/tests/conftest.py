from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.security import ROLE_ADMIN, ROLE_AUDITOR, hash_password
from app.database.base import Base
from app.database.seed import seed_roles_and_settings
from app.database.session import get_db
from app.main import app
from app.models.auth import Role, User
from app.services.model_registry_service import clear_model_cache, sync_manifest_to_db


@pytest.fixture(scope="module")
def test_client(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("creditiq_test_db") / "test_creditiq.db"
    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)

    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    try:
        seed_roles_and_settings(db)
        sync_manifest_to_db(db)

        admin_role = db.query(Role).filter(Role.name == ROLE_ADMIN).one()
        auditor_role = db.query(Role).filter(Role.name == ROLE_AUDITOR).one()

        db.add(
            User(
                email="admin@creditiq.io",
                full_name="Test Admin",
                hashed_password=hash_password("AdminPass123!"),
                role_id=admin_role.id,
                is_active=True,
            )
        )
        db.add(
            User(
                email="auditor@creditiq.io",
                full_name="Test Auditor",
                hashed_password=hash_password("AuditorPass123!"),
                role_id=auditor_role.id,
                is_active=True,
            )
        )
        db.commit()
    finally:
        db.close()

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    clear_model_cache()
    with TestClient(app) as client:
        yield client, TestingSessionLocal
    app.dependency_overrides.clear()
    clear_model_cache()
