import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.assistant import handle_message, reset_session
from app.database import Base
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


def test_unclear_speech_asks_repeat_then_switches_to_text(db):
    citizen = db.query(Citizen).first()
    sid = "test-unclear-1"
    reset_session(sid)

    # First unclear (<2 words)
    r1 = handle_message(db, sid, citizen, "en-IN", "uh", speech_confidence=0.9, is_voice=True)
    assert r1.unclear_count == 1
    assert r1.switch_to_text is False
    assert "repeat" in r1.reply_text.lower()

    # Second unclear (low confidence) -> switches to text
    r2 = handle_message(db, sid, citizen, "en-IN", "water problem", speech_confidence=0.2, is_voice=True)
    assert r2.unclear_count == 2
    assert r2.switch_to_text is True


def test_telugu_conversation_and_confirm_avunu(db):
    citizen = db.query(Citizen).first()
    sid = "test-te-1"
    reset_session(sid)

    # User states water problem without location or duration
    r1 = handle_message(db, sid, citizen, "te-IN", "Ma street lo water supply ravatam ledu", is_voice=True)
    assert r1.state == "collecting"
    assert r1.draft["category"] == "Water supply"

    # Answer location
    r2 = handle_message(db, sid, citizen, "te-IN", "Gandhi Chowk", is_voice=True)
    assert r2.state == "collecting"
    assert r2.draft["location_text"] == "Gandhi Chowk"

    # Answer duration -> moves to confirming
    r3 = handle_message(db, sid, citizen, "te-IN", "3 days", is_voice=True)
    assert r3.state == "confirming"
    assert "yes" in r3.action_buttons

    # Confirm with Telugu "avunu"
    r4 = handle_message(db, sid, citizen, "te-IN", "avunu", is_voice=True, consent_to_submit=True)
    assert r4.state == "registered"
    assert r4.complaint is not None
    assert r4.complaint.category == "Water supply"
    assert r4.complaint.location_text == "Gandhi Chowk"
