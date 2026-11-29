import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.seed import seed_database


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    seed_database(db)
    db.close()

    def override_get_db():
        s = TestingSessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_full_acceptance_journey(client: TestClient):
    # 1. Citizen login (Telugu)
    login = client.post(
        "/api/citizens/login",
        json={"phone": "9988776655", "language": "te-IN", "name": "Ravi", "consent_given": True},
    )
    assert login.status_code == 200
    citizen_id = login.json()["id"]
    sid = "e2e-session-1"

    # 2. Speak water complaint in Telugu/Tenglish
    m1 = client.post(
        "/api/assistant/message",
        json={"session_id": sid, "citizen_id": citizen_id, "language": "te-IN", "text": "Ma street lo water supply ledu"},
    ).json()
    assert m1["state"] == "collecting"

    # 3. Answer area & duration
    m2 = client.post(
        "/api/assistant/message",
        json={"session_id": sid, "citizen_id": citizen_id, "language": "te-IN", "text": "Nehru Nagar"},
    ).json()
    assert m2["state"] == "collecting"

    m3 = client.post(
        "/api/assistant/message",
        json={"session_id": sid, "citizen_id": citizen_id, "language": "te-IN", "text": "3 days"},
    ).json()
    assert m3["state"] == "confirming"

    # 4. Confirm with yes
    m4 = client.post(
        "/api/assistant/message",
        json={
            "session_id": sid,
            "citizen_id": citizen_id,
            "language": "te-IN",
            "text": "yes",
            "consent_to_submit": True,
        },
    ).json()
    assert m4["state"] == "registered"
    public_id = m4["complaint"]["public_id"]

    # 5. Ask for status
    st1 = client.post(
        "/api/assistant/message",
        json={"session_id": sid, "citizen_id": citizen_id, "language": "te-IN", "text": "What is the status of my complaint?"},
    ).json()
    assert st1["complaint"]["status"] == "Registered"

    # 6. Simulate time passing past 48h deadline
    sim = client.post("/api/demo/simulate-time", json={"hours": 49}).json()
    assert public_id in sim["escalated_ids"]

    # Citizen checks status again -> sees Escalated notice
    st2 = client.post(
        "/api/assistant/message",
        json={"session_id": sid, "citizen_id": citizen_id, "language": "en-IN", "text": "status"},
    ).json()
    assert st2["complaint"]["status"] == "Escalated"
    assert "escalated" in st2["reply_text"].lower()

    # 7. Authority logs in, filters by category, marks In Progress then Resolved
    auth = client.post("/api/authorities/login", json={"username": "engineer1", "passcode": "1234"})
    assert auth.status_code == 200

    filtered = client.get("/api/complaints", params={"category": "Water supply"}).json()
    assert any(item["public_id"] == public_id for item in filtered)

    p1 = client.patch(
        f"/api/complaints/{public_id}/status",
        json={"status": "In Progress", "authority_username": "engineer1"},
    )
    assert p1.status_code == 200
    assert p1.json()["status"] == "In Progress"

    p2 = client.patch(
        f"/api/complaints/{public_id}/status",
        json={"status": "Resolved by Authority", "authority_username": "engineer1"},
    )
    assert p2.status_code == 200
    assert p2.json()["status"] == "Resolved by Authority"

    # 8. Citizen answers "no" to "Is it fixed?" -> reopens at level 3
    st3 = client.post(
        "/api/assistant/message",
        json={"session_id": sid, "citizen_id": citizen_id, "language": "en-IN", "text": "status"},
    ).json()
    assert st3["state"] == "awaiting_feedback"

    fb = client.post(
        "/api/assistant/message",
        json={"session_id": sid, "citizen_id": citizen_id, "language": "en-IN", "text": "no"},
    ).json()
    assert fb["complaint"]["status"] == "Reopened"
    assert fb["complaint"]["escalation_level"] == 3
    assert len(fb["complaint"]["events"]) >= 5
