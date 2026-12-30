"""Phase 1 automated tests: database schema, auth lifecycle, security, and RBAC."""

import os
import sys
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app as fastapi_app
import app.models  # noqa: F401
from app.models.common import (
    AccountStatus,
    LocationSource,
    ResponderVerificationStatus,
    UserRole,
)
from app.models.emergencies import Emergency, EmergencyLocation
from app.models.support import AuditLog
from app.models.users import User

REQUIRED_TABLES = {
    "users",
    "victim_profiles",
    "responder_profiles",
    "emergency_contacts",
    "emergencies",
    "emergency_locations",
    "responder_assignments",
    "responder_location_updates",
    "notifications",
    "emergency_status_history",
    "ai_classifications",
    "first_aid_sources",
    "audit_logs",
}


@pytest.fixture()
def test_db(tmp_path) -> Generator[tuple[Session, TestClient], None, None]:
    db_file = tmp_path / "test_rescue360.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(Engine, "connect")
    def _fk_on(dbapi_connection, _connection_record) -> None:
        if dbapi_connection.__class__.__module__.startswith("sqlite3"):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def _override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    fastapi_app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(fastapi_app)
    db = TestingSessionLocal()
    try:
        yield db, client
    finally:
        db.close()
        fastapi_app.dependency_overrides.clear()
        engine.dispose()


def test_all_13_tables_exist(test_db):
    db, _ = test_db
    existing = set(inspect(db.bind).get_table_names())
    assert REQUIRED_TABLES.issubset(existing), f"Missing tables: {REQUIRED_TABLES - existing}"


def test_health_and_root(test_db):
    _, client = test_db
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert "RESCUE360" in root_res.text

    api_res = client.get("/api")
    assert api_res.status_code == 200
    assert api_res.json()["docs"] == "/docs"

    health_res = client.get("/health")
    assert health_res.status_code == 200
    body = health_res.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_victim_register_login_me_and_audit(test_db):
    db, client = test_db
    reg = client.post(
        "/auth/register",
        json={
            "full_name": "Aarav Sharma",
            "email": "Aarav@Example.com",
            "phone": "+919876543210",
            "password": "StrongPassword123!",
            "role": "victim",
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    assert data["user"]["email"] == "aarav@example.com"
    assert data["user"]["role"] == "victim"
    assert data["user"]["victim_profile"] is not None
    assert "password_hash" not in data["user"]

    # Duplicate email blocked
    dup = client.post(
        "/auth/register",
        json={
            "full_name": "Duplicate User",
            "email": "aarav@example.com",
            "password": "StrongPassword123!",
            "role": "victim",
        },
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/auth/login",
        json={"email": "aarav@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Valid login + /auth/me
    login = client.post(
        "/auth/login",
        json={"email": "aarav@example.com", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    tokens = login.json()

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "aarav@example.com"

    # Refresh token must NOT work as an access token
    bad_use = client.get("/auth/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
    assert bad_use.status_code == 401

    # Refresh endpoint returns new tokens
    ref = client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert ref.status_code == 200
    assert ref.json()["access_token"]

    # Audit log captured register & login without storing secrets
    actions = [row.action for row in db.query(AuditLog).all()]
    assert "auth.register" in actions
    assert "auth.login" in actions


def test_public_admin_registration_rejected(test_db):
    _, client = test_db
    res = client.post(
        "/auth/register",
        json={
            "full_name": "Fake Admin",
            "email": "fakeadmin@example.com",
            "password": "StrongPassword123!",
            "role": "admin",
        },
    )
    assert res.status_code == 422


def test_rbac_and_responder_pending_verification(test_db):
    db, client = test_db
    victim_tok = client.post(
        "/auth/register",
        json={
            "full_name": "Victim One",
            "email": "victim1@example.com",
            "password": "StrongPassword123!",
            "role": "victim",
        },
    ).json()["access_token"]

    resp_data = client.post(
        "/auth/register",
        json={
            "full_name": "Responder One",
            "email": "responder1@example.com",
            "password": "StrongPassword123!",
            "role": "responder",
            "capabilities": "First Aid, CPR",
        },
    ).json()
    resp_tok = resp_data["access_token"]
    assert resp_data["user"]["account_status"] == AccountStatus.PENDING_VERIFICATION.value
    assert (
        resp_data["user"]["responder_profile"]["verification_status"]
        == ResponderVerificationStatus.PENDING.value
    )

    # Seed an admin directly in DB
    admin = User(
        full_name="System Admin",
        email="admin@example.com",
        password_hash=hash_password("AdminPass123!"),
        role=UserRole.ADMIN,
        account_status=AccountStatus.ACTIVE,
        is_active=True,
    )
    db.add(admin)
    db.commit()
    admin_tok = client.post(
        "/auth/login",
        json={"email": "admin@example.com", "password": "AdminPass123!"},
    ).json()["access_token"]

    # Victim RBAC
    assert client.get("/rbac/victim-check", headers={"Authorization": f"Bearer {victim_tok}"}).status_code == 200
    assert client.get("/rbac/responder-check", headers={"Authorization": f"Bearer {victim_tok}"}).status_code == 403
    assert client.get("/rbac/admin-check", headers={"Authorization": f"Bearer {victim_tok}"}).status_code == 403

    # Responder RBAC (pending verification -> eligible_for_dispatch is False)
    r_check = client.get("/rbac/responder-check", headers={"Authorization": f"Bearer {resp_tok}"})
    assert r_check.status_code == 200
    assert r_check.json()["eligible_for_dispatch"] is False
    assert client.get("/rbac/admin-check", headers={"Authorization": f"Bearer {resp_tok}"}).status_code == 403

    # Admin RBAC
    assert client.get("/rbac/admin-check", headers={"Authorization": f"Bearer {admin_tok}"}).status_code == 200
    assert client.get("/rbac/victim-check", headers={"Authorization": f"Bearer {admin_tok}"}).status_code == 403

    # Unauthenticated request rejected
    assert client.get("/auth/me").status_code == 401


def test_location_check_constraint_enforced(test_db):
    db, client = test_db
    user_id = client.post(
        "/auth/register",
        json={
            "full_name": "Constraint Tester",
            "email": "ct@example.com",
            "password": "StrongPassword123!",
            "role": "victim",
        },
    ).json()["user"]["id"]

    emg = Emergency(
        reference_code="R360-TEST-0001",
        creator_user_id=user_id,
        idempotency_key="idem-test-0001",
    )
    db.add(emg)
    db.flush()

    bad_loc = EmergencyLocation(
        emergency_id=emg.id,
        latitude=120.0,  # invalid latitude (> 90)
        longitude=77.5946,
        source=LocationSource.GPS,
    )
    db.add(bad_loc)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
