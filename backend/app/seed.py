import hashlib
from datetime import timedelta
from sqlalchemy.orm import Session

from app.business_rules import CATEGORY_CONFIG, hash_phone
from app.clock import get_now, reset_clock
from app.config import settings
from app.models import Authority, Citizen, Complaint, ComplaintEvent, Department, SLARule


def _hash_passcode(passcode: str) -> str:
    return hashlib.sha256(f"{settings.salt_secret}:auth:{passcode}".encode("utf-8")).hexdigest()


def seed_database(db: Session, force_reset: bool = False) -> None:
    """Seed departments, SLA rules, authorities, demo citizen, and 12 realistic complaints."""
    if force_reset:
        db.query(ComplaintEvent).delete()
        db.query(Complaint).delete()
        db.query(SLARule).delete()
        db.query(Authority).delete()
        db.query(Department).delete()
        db.query(Citizen).delete()
        db.commit()
        reset_clock(db)

    if db.query(Department).count() > 0:
        return

    now = get_now(db)

    # 1. Departments & SLA Rules
    dept_map = {}
    for category, (dept_name, hours) in CATEGORY_CONFIG.items():
        if dept_name not in dept_map:
            dept = Department(name=dept_name, description=f"Municipal {dept_name} Department")
            db.add(dept)
            db.flush()
            dept_map[dept_name] = dept
        else:
            dept = dept_map[dept_name]

        db.add(SLARule(category=category, department_id=dept.id, resolution_hours=hours))

    # 2. Seeded Authority Accounts (Levels 1, 2, 3)
    authorities = [
        Authority(
            username="ward1",
            name="Ramesh Verma",
            role_title="Ward Officer",
            level=1,
            department_id=dept_map["Water Board"].id,
            passcode_hash=_hash_passcode("1234"),
        ),
        Authority(
            username="engineer1",
            name="Priya Nair",
            role_title="Municipal Engineer",
            level=2,
            department_id=None,
            passcode_hash=_hash_passcode("1234"),
        ),
        Authority(
            username="commissioner1",
            name="Dr. Arvind Rao",
            role_title="Commissioner",
            level=3,
            department_id=None,
            passcode_hash=_hash_passcode("1234"),
        ),
    ]
    db.add_all(authorities)

    # 3. Demo Citizen (mock login code: 9876543210)
    demo_citizen = Citizen(
        phone_hash=hash_phone("9876543210"),
        name="Lakshmi Devi",
        language="te-IN",
        consent_given=True,
        created_at=now - timedelta(days=10),
    )
    other_citizen = Citizen(
        phone_hash=hash_phone("9123456780"),
        name="Suresh Kumar",
        language="hi-IN",
        consent_given=True,
        created_at=now - timedelta(days=8),
    )
    db.add_all([demo_citizen, other_citizen])
    db.flush()

    # 4. 12 Seeded Complaints across categories and statuses (2 overdue, 1 awaiting citizen confirmation)
    seeded_specs = [
        # (public_id, citizen, cat, desc, transcript, lang, loc, landmark, dur, urgency, status, lvl, created_ago_h, due_offset_h, resolved_ago_h, confirmed, feedback)
        (
            "AS-2026-0001", demo_citizen, "Water supply",
            "No drinking water supply in morning hours for 3 days",
            "Ma street lo 3 days nundi water supply ravatam ledu", "te-IN",
            "Gandhi Nagar, Ward 12", "Near Hanuman Temple", "3 days", "high",
            "Registered", 1, 4, 44, None, None, None,
        ),
        (
            "AS-2026-0002", other_citizen, "Garbage",
            "Garbage bin overflowing onto the main road",
            "Mere area mein kachra bhar gaya hai, 2 din se gaadi nahi aayi", "hi-IN",
            "Shastri Colony, Sector 4", "Opposite Primary School", "2 days", "high",
            "Escalated", 2, 30, -4, None, None, None,  # Overdue!
        ),
        (
            "AS-2026-0003", demo_citizen, "Streetlight",
            "Three streetlights not working near bus stop, unsafe at night",
            "Bus stop deggara streetlights pani cheyatam ledu", "te-IN",
            "MG Road", "Old Bus Stand", "5 days", "normal",
            "Resolved by Authority", 1, 36, 12, 2, None, None,  # Awaiting citizen confirmation!
        ),
        (
            "AS-2026-0004", other_citizen, "Drainage and sewage",
            "Blocked storm drain causing stagnant water and foul smell",
            "Nali jaam ho gayi hai aur paani road par beh raha hai", "hi-IN",
            "Subhash Chowk", "Behind Post Office", "4 days", "high",
            "In Progress", 1, 20, 52, None, None, None,
        ),
        (
            "AS-2026-0005", demo_citizen, "Roads and potholes",
            "Deep pothole at junction causing two-wheeler accidents",
            "Main junction has a huge pothole since last week", "en-IN",
            "Station Road", "Near Railway Crossing", "1 week", "high",
            "Assigned", 1, 48, 120, None, None, None,
        ),
        (
            "AS-2026-0006", other_citizen, "Water supply",
            "Contaminated muddy water coming from tap",
            "Paani ganda aur peela aa raha hai", "hi-IN",
            "Nehru Basti", "Near Water Tank", "2 days", "critical",
            "Escalated", 2, 55, -7, None, None, None,  # Overdue!
        ),
        (
            "AS-2026-0007", demo_citizen, "Garbage",
            "Dead animal and waste not cleared near market",
            "Market pakkana chetta clear cheyatam ledu", "te-IN",
            "Rythu Bazaar Road", "Vegetable Market Gate", "1 day", "high",
            "In Progress", 1, 10, 14, None, None, None,
        ),
        (
            "AS-2026-0008", other_citizen, "Streetlight",
            "Sparking electric pole and flickering street lamp",
            "Electric pole near park is sparking", "en-IN",
            "Ambedkar Park Lane", "East Gate", "1 day", "critical",
            "Assigned", 1, 12, 36, None, None, None,
        ),
        (
            "AS-2026-0009", demo_citizen, "Drainage and sewage",
            "Manhole cover broken and open near school",
            "School mundu drainage cover pagilipoyindi", "te-IN",
            "Vidya Nagar", "Zilla Parishad School", "3 days", "critical",
            "Reopened", 2, 90, 24, None, False, "Cover was only temporarily covered with wood, broke again.",
        ),
        (
            "AS-2026-0010", other_citizen, "Roads and potholes",
            "Road washed away after rain near bridge",
            "Bridge ke paas road toot gayi hai", "hi-IN",
            "Nadi Kinara Road", "Old Bridge", "10 days", "normal",
            "Confirmed by Citizen", 1, 160, 8, 24, True, "Repaired properly, thank you.",
        ),
        (
            "AS-2026-0011", demo_citizen, "Other",
            "Stray dog menace near hospital entrance",
            "Hospital entrance deggara stray dogs ekkuva unnayi", "te-IN",
            "Civil Hospital Road", "Main OPD Gate", "1 week", "normal",
            "Registered", 1, 6, 114, None, None, None,
        ),
        (
            "AS-2026-0012", other_citizen, "Garbage",
            "Irregular door-to-door waste collection",
            "Kachra gaadi roz nahi aati", "hi-IN",
            "Patel Nagar", "Lane 3", "4 days", "low",
            "Confirmed by Citizen", 1, 40, 2, 10, True, "Collection resumed daily.",
        ),
    ]

    for (
        pid, cit, cat, desc, transcript, lang, loc, landmark, dur, urg,
        status, lvl, created_ago, due_off, resolved_ago, confirmed, fb
    ) in seeded_specs:
        dept_name, _ = CATEGORY_CONFIG[cat]
        dept = dept_map[dept_name]
        created_at = now - timedelta(hours=created_ago)
        due_at = now + timedelta(hours=due_off)
        resolved_at = (now - timedelta(hours=resolved_ago)) if resolved_ago is not None else None

        c = Complaint(
            public_id=pid,
            citizen_id=cit.id,
            category=cat,
            description=desc,
            original_transcript=transcript,
            language=lang,
            location_text=loc,
            landmark=landmark,
            duration_text=dur,
            urgency=urg,
            status=status,
            department_id=dept.id,
            escalation_level=lvl,
            is_critical_overdue=(lvl == 3 and due_off < 0),
            created_at=created_at,
            due_at=due_at,
            resolved_at=resolved_at,
            citizen_confirmed=confirmed,
            feedback=fb,
        )
        db.add(c)
        db.flush()

        db.add(
            ComplaintEvent(
                complaint_id=c.id,
                event_type="registered",
                actor_type="citizen",
                actor_name=cit.name or "Citizen",
                message=f"Complaint {pid} registered under {cat} and assigned to {dept_name}.",
                created_at=created_at,
            )
        )
        if status in ("Assigned", "In Progress", "Resolved by Authority", "Confirmed by Citizen"):
            db.add(
                ComplaintEvent(
                    complaint_id=c.id,
                    event_type="status_update",
                    actor_type="authority",
                    actor_name="Ramesh Verma (Ward Officer)",
                    message=f"Complaint marked as {status}.",
                    created_at=created_at + timedelta(hours=2),
                )
            )
        if status == "Escalated":
            db.add(
                ComplaintEvent(
                    complaint_id=c.id,
                    event_type="escalated",
                    actor_type="system",
                    actor_name="Escalation Engine",
                    message=f"Deadline exceeded. Escalated to Level {lvl}.",
                    created_at=created_at + timedelta(hours=24),
                )
            )
        if status == "Reopened":
            db.add(
                ComplaintEvent(
                    complaint_id=c.id,
                    event_type="reopened",
                    actor_type="citizen",
                    actor_name=cit.name or "Citizen",
                    message=f"Citizen reported issue not fixed. Reopened at Level {lvl}.",
                    created_at=now - timedelta(hours=4),
                )
            )

    db.commit()
