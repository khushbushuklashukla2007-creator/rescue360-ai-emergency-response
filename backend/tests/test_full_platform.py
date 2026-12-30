"""Automated tests covering RESCUE360 Phases 2-6 APIs, safety rules, and concurrency."""

import os
import sys
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app as fastapi_app
import app.models  # noqa: F401
from app.models.common import AccountStatus, UserRole
from app.models.users import User


@pytest.fixture()
def ctx(tmp_path) -> Generator[tuple[Session, TestClient, dict[str, str]], None, None]:
    db_file = tmp_path / "test_full.db"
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

    # Seed Admin
    admin = User(
        full_name="Test Admin",
        email="admin@example.com",
        password_hash=hash_password("AdminTest!123"),
        role=UserRole.ADMIN,
        account_status=AccountStatus.ACTIVE,
        is_active=True,
    )
    db.add(admin)
    db.commit()

    tokens = {
        "admin": client.post(
            "/auth/login", json={"email": "admin@example.com", "password": "AdminTest!123"}
        ).json()["access_token"],
        "victim": client.post(
            "/auth/register",
            json={
                "full_name": "Victim Test",
                "email": "victim@example.com",
                "password": "Password!123",
                "role": "victim",
            },
        ).json()["access_token"],
        "resp1": client.post(
            "/auth/register",
            json={
                "full_name": "Responder One",
                "email": "resp1@example.com",
                "password": "Password!123",
                "role": "responder",
                "capabilities": "CPR, First Aid",
            },
        ).json()["access_token"],
        "resp2": client.post(
            "/auth/register",
            json={
                "full_name": "Responder Two",
                "email": "resp2@example.com",
                "password": "Password!123",
                "role": "responder",
                "capabilities": "Fire Safety",
            },
        ).json()["access_token"],
    }
    try:
        yield db, client, tokens
    finally:
        db.close()
        fastapi_app.dependency_overrides.clear()
        engine.dispose()


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_sos_idempotency_no_downgrade_and_tracking_link(ctx):
    _, client, tokens = ctx

    # Add a trusted family contact first
    fc = client.post(
        "/family/contacts",
        headers=_hdr(tokens["victim"]),
        json={
            "contact_name": "Meera",
            "phone": "+919811112222",
            "relationship_label": "Mother",
            "notify_consent": True,
        },
    )
    assert fc.status_code == 201
    assert len(client.get("/family/contacts", headers=_hdr(tokens["victim"])).json()) == 1

    # Create Critical SOS
    payload = {
        "idempotency_key": "idem-unique-key-1001",
        "category": "Other",
        "priority": "Critical",
        "description": "Minor scratch on hand",  # Would normally classify lower — MUST stay Critical!
        "latitude": 12.9756,
        "longitude": 77.6066,
        "accuracy_meters": 4.2,
        "manual_address": "MG Road, Bengaluru",
    }
    r1 = client.post("/emergencies/sos", headers=_hdr(tokens["victim"]), json=payload)
    assert r1.status_code == 201, r1.text
    emg = r1.json()
    assert emg["priority"] == "Critical"
    assert emg["priority_locked_by_human"] is True
    assert emg["tracking_token"]
    assert emg["tracking_active"] is True

    # Retry with same idempotency_key -> no duplicate created
    r2 = client.post("/emergencies/sos", headers=_hdr(tokens["victim"]), json=payload)
    assert r2.status_code == 201
    assert r2.json()["id"] == emg["id"]
    assert r2.json()["duplicate_reused"] is True

    # Public tracking link works while active
    trk = client.get(f"/track/{emg['tracking_token']}")
    assert trk.status_code == 200
    assert trk.json()["reference_code"] == emg["reference_code"]

    # Revoke tracking link -> returns 410 Gone
    rev = client.post(f"/emergencies/{emg['id']}/tracking-link/revoke", headers=_hdr(tokens["victim"]))
    assert rev.status_code == 200
    assert client.get(f"/track/{emg['tracking_token']}").status_code == 410

    # Family contact delete works
    assert client.delete(f"/family/contacts/{fc.json()['id']}", headers=_hdr(tokens["victim"])).status_code == 200
    assert len(client.get("/family/contacts", headers=_hdr(tokens["victim"])).json()) == 0


def test_responder_verification_atomic_accept_and_resolution(ctx):
    _, client, tokens = ctx

    # Create SOS
    emg = client.post(
        "/emergencies/sos",
        headers=_hdr(tokens["victim"]),
        json={
            "idempotency_key": "idem-atomic-2001",
            "category": "Cardiac",
            "description": "Unresponsive person not breathing near metro gate",
            "latitude": 12.9716,
            "longitude": 77.5946,
        },
    ).json()
    assert emg["priority"] == "Critical"

    # Unverified responder MUST be blocked from accepting
    blocked = client.post(f"/responders/accept/{emg['id']}", headers=_hdr(tokens["resp1"]))
    assert blocked.status_code == 403

    # Admin verifies both responders
    responders = client.get("/admin/responders", headers=_hdr(tokens["admin"])).json()
    for r in responders:
        v = client.patch(
            f"/admin/responders/{r['id']}/verify",
            headers=_hdr(tokens["admin"]),
            json={"verification_status": "verified", "notes": "ID checked"},
        )
        assert v.status_code == 200

    # Both responders go online
    assert client.post(
        "/responders/availability",
        headers=_hdr(tokens["resp1"]),
        json={"is_available": True, "latitude": 12.975, "longitude": 77.600},
    ).status_code == 200
    assert client.post(
        "/responders/availability",
        headers=_hdr(tokens["resp2"]),
        json={"is_available": True, "latitude": 12.960, "longitude": 77.610},
    ).status_code == 200

    # First responder accepts -> 200 OK
    a1 = client.post(f"/responders/accept/{emg['id']}", headers=_hdr(tokens["resp1"]))
    assert a1.status_code == 200
    assert a1.json()["status"] == "Accepted"

    # Second responder tries to accept same emergency -> 409 Conflict!
    a2 = client.post(f"/responders/accept/{emg['id']}", headers=_hdr(tokens["resp2"]))
    assert a2.status_code == 409

    # First responder sends live GPS update
    loc = client.post(
        "/responders/location",
        headers=_hdr(tokens["resp1"]),
        json={"emergency_id": emg["id"], "latitude": 12.973, "longitude": 77.597, "accuracy_meters": 5.0},
    )
    assert loc.status_code == 200

    # Update status En Route -> Resolved
    assert client.patch(
        f"/emergencies/{emg['id']}/status",
        headers=_hdr(tokens["resp1"]),
        json={"status": "En Route"},
    ).status_code == 200
    res = client.patch(
        f"/emergencies/{emg['id']}/status",
        headers=_hdr(tokens["resp1"]),
        json={"status": "Resolved", "reason": "Handed over to ambulance crew"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "Resolved"
    assert res.json()["tracking_active"] is False

    # Admin analytics reflects resolved emergency
    analytics = client.get("/admin/analytics", headers=_hdr(tokens["admin"])).json()
    assert analytics["total_emergencies"] == 1
    assert analytics["resolved_emergencies"] == 1
    assert analytics["verified_responders"] == 2
    assert len(client.get("/admin/audit-logs", headers=_hdr(tokens["admin"])).json()) >= 4


def test_grounded_first_aid_citations_and_fallback(ctx):
    _, client, _ = ctx

    # Known topic -> returns grounded answer with citations
    hit = client.post("/ai/first-aid", json={"question": "Someone collapsed and is not breathing, how do I do CPR?"})
    assert hit.status_code == 200
    body = hit.json()
    assert body["found"] is True
    assert body["urgent_call_112"] is True
    assert len(body["citations"]) >= 1
    assert body["citations"][0]["version"] == "1.0.0"

    # Unknown topic -> refuses to invent steps and advises 112
    miss = client.post("/ai/first-aid", json={"question": "How do I perform open heart surgery with a kitchen knife?"})
    assert miss.status_code == 200
    mbody = miss.json()
    assert mbody["found"] is False
    assert mbody["urgent_call_112"] is True
    assert "112" in mbody["answer"]
    assert mbody["citations"] == []

    # Sources endpoint lists synced approved docs
    sources = client.get("/ai/first-aid/sources").json()
    assert len(sources) >= 7
