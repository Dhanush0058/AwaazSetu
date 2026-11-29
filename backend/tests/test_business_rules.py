import re
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.business_rules import (
    check_and_escalate_overdue,
    create_complaint,
    record_citizen_feedback,
    update_complaint_status,
)
from app.clock import advance_time, get_now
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


def test_create_complaint_and_sla(db):
    citizen = db.query(Citizen).first()
    c = create_complaint(
        db=db,
        citizen=citizen,
        category="Water supply",
        description="No water in pipe",
        original_transcript="Ma street lo water supply ledu",
        language="te-IN",
        location_text="Gandhi Chowk",
        duration_text="3 days",
    )
    assert re.match(r"^AS-\d{4}-\d{4}$", c.public_id)
    assert c.department.name == "Water Board"
    assert c.status == "Registered"
    assert c.escalation_level == 1
    assert round((c.due_at - c.created_at).total_seconds() / 3600) == 48
    assert len(c.events) == 1


def test_escalation_chain_and_critical_overdue(db):
    citizen = db.query(Citizen).first()
    c = create_complaint(
        db=db,
        citizen=citizen,
        category="Garbage",  # 24h SLA
        description="Overflowing bin",
        original_transcript="Garbage overflow",
        language="en-IN",
        location_text="Market Road",
    )
    # Advance past 24h -> Level 2, 50% SLA = 12h
    advance_time(db, 25)
    escalated = check_and_escalate_overdue(db)
    assert any(item.id == c.id for item in escalated)
    db.refresh(c)
    assert c.escalation_level == 2
    assert c.status == "Escalated"
    assert not c.is_critical_overdue

    # Advance past 12h -> Level 3, Critical Overdue
    advance_time(db, 13)
    check_and_escalate_overdue(db)
    db.refresh(c)
    assert c.escalation_level == 3
    assert c.status == "Escalated"
    assert c.is_critical_overdue is True


def test_honesty_rule_and_reopen_flow(db):
    citizen = db.query(Citizen).first()
    c = create_complaint(
        db=db,
        citizen=citizen,
        category="Streetlight",
        description="Dark street",
        original_transcript="Streetlight broken",
        language="en-IN",
        location_text="Station Road",
    )
    # Cannot submit feedback before Resolved by Authority
    with pytest.raises(ValueError):
        record_citizen_feedback(db, c, fixed=False)

    update_complaint_status(db, c, "In Progress", actor_name="Ramesh Verma")
    update_complaint_status(db, c, "Resolved by Authority", actor_name="Ramesh Verma")
    assert c.status == "Resolved by Authority"

    # Citizen says NOT fixed -> Reopened and escalated to level 2
    record_citizen_feedback(db, c, fixed=False, comment="Still dark")
    assert c.status == "Reopened"
    assert c.escalation_level == 2
    assert c.resolved_at is None
    assert any(e.event_type == "reopened" for e in c.events)
