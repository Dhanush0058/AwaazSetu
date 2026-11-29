from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.business_rules import CATEGORY_CONFIG, create_complaint, record_citizen_feedback, update_complaint_status
from app.config import settings
from app.database import Base, get_db
from app.llm_service import extract_utterance, rule_based_extract
from app.main import app
from app.models import Citizen
from app.seed import seed_database


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    seed_database(session)
    yield session
    session.close()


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


@pytest.mark.parametrize("category,expected", list(CATEGORY_CONFIG.items()))
def test_all_categories_departments_and_slas(db, category, expected):
    dept_name, sla_hours = expected
    citizen = db.query(Citizen).first()
    c = create_complaint(
        db=db,
        citizen=citizen,
        category=category,
        description=f"Issue in {category}",
        original_transcript=f"Issue in {category}",
        language="en-IN",
        location_text="Ward 5",
    )
    assert c.department.name == dept_name
    assert round((c.due_at - c.created_at).total_seconds() / 3600) == sla_hours


@pytest.mark.parametrize(
    "utterance,lang,expected_cat",
    [
        ("Mere area mein drainage problem hai", "hi-IN", "Drainage and sewage"),
        ("Ma street lo water supply ledu", "te-IN", "Water supply"),
        ("Street kuppai niraiya irukku", "ta-IN", "Garbage"),
        ("Namma rasthe nalli gundi ide", "kn-IN", "Roads and potholes"),
        ("Streetlight not working near park", "en-IN", "Streetlight"),
    ],
)
def test_multilingual_and_codemixed_extraction(utterance, lang, expected_cat):
    res = rule_based_extract(utterance, lang)
    assert res.category == expected_cat


@pytest.mark.parametrize("yes_word", ["yes", "haan", "avunu", "aam", "houdu"])
def test_multilingual_confirm_yes(yes_word):
    res = rule_based_extract(yes_word, "en-IN")
    assert res.intent == "confirm_yes"


@pytest.mark.parametrize("no_word", ["no", "nahi", "ledu", "illai", "illa"])
def test_multilingual_confirm_no(no_word):
    res = rule_based_extract(no_word, "en-IN")
    assert res.intent == "confirm_no"


def test_positive_citizen_feedback_closes_complaint(db):
    citizen = db.query(Citizen).first()
    c = create_complaint(
        db=db,
        citizen=citizen,
        category="Garbage",
        description="Overflowing bin",
        original_transcript="Garbage overflow",
        language="en-IN",
        location_text="Market",
    )
    update_complaint_status(db, c, "Resolved by Authority", actor_name="Ward Officer")
    record_citizen_feedback(db, c, fixed=True, comment="Cleaned completely")
    assert c.status == "Confirmed by Citizen"
    assert c.citizen_confirmed is True
    assert any(e.event_type == "citizen_confirmed" for e in c.events)


def test_llm_retry_and_fallback(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "dummy-key")
    with patch("app.llm_service._call_llm_once", side_effect=ValueError("Invalid JSON")) as mock_call:
        res = extract_utterance("No water near Gandhi Chowk for 2 days", "en-IN")
        assert mock_call.call_count == 2  # Initial try + 1 retry
        assert res.category == "Water supply"
        assert res.location_text == "Gandhi Chowk"
        assert res.duration_text == "2 days"


def test_privacy_consent_and_delete_citizen_data(client: TestClient):
    # Consent required
    bad = client.post(
        "/api/citizens/login",
        json={"phone": "9000011111", "language": "hi-IN", "consent_given": False},
    )
    assert bad.status_code == 400

    # Login with consent
    ok = client.post(
        "/api/citizens/login",
        json={"phone": "9000011111", "language": "hi-IN", "name": "Anita", "consent_given": True},
    )
    assert ok.status_code == 200
    cid = ok.json()["id"]

    # View citizen data
    get_res = client.get(f"/api/citizens/{cid}")
    assert get_res.status_code == 200
    assert get_res.json()["name"] == "Anita"

    # Delete citizen data
    del_res = client.delete(f"/api/citizens/{cid}")
    assert del_res.status_code == 200
    assert client.get(f"/api/citizens/{cid}").status_code == 404


def test_authority_filters_and_invalid_transitions(client: TestClient):
    # Invalid authority login
    bad_auth = client.post("/api/authorities/login", json={"username": "ward1", "passcode": "wrong"})
    assert bad_auth.status_code == 401

    # Filter escalated only
    esc = client.get("/api/complaints", params={"escalated_only": True}).json()
    assert len(esc) >= 2
    assert all(c["status"] == "Escalated" or c["escalation_level"] > 1 for c in esc)

    # Unauthorized status update
    unauth = client.patch(
        "/api/complaints/AS-2026-0001/status",
        json={"status": "In Progress", "authority_username": "hacker"},
    )
    assert unauth.status_code == 403
