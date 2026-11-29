import hashlib
from datetime import timedelta
from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.clock import get_now
from app.config import settings
from app.models import Citizen, Complaint, ComplaintEvent, Department, SLARule

# Category -> (Department Name, SLA Hours)
CATEGORY_CONFIG: Dict[str, Tuple[str, int]] = {
    "Water supply": ("Water Board", 48),
    "Garbage": ("Sanitation", 24),
    "Streetlight": ("Electrical", 48),
    "Drainage and sewage": ("Drainage", 72),
    "Roads and potholes": ("Roads and Buildings", 7 * 24),
    "Other": ("General Grievance Cell", 5 * 24),
}

VALID_STATUSES: List[str] = [
    "Registered",
    "Assigned",
    "In Progress",
    "Escalated",
    "Resolved by Authority",
    "Confirmed by Citizen",
    "Reopened",
]

ESCALATION_LEVELS: Dict[int, str] = {
    1: "Ward Officer",
    2: "Municipal Engineer",
    3: "Commissioner",
}

# Allowed authority status transitions (Honesty rule: only authority can set Resolved by Authority)
AUTHORITY_ALLOWED_TRANSITIONS: Dict[str, List[str]] = {
    "Registered": ["Assigned", "In Progress", "Resolved by Authority"],
    "Assigned": ["In Progress", "Resolved by Authority"],
    "In Progress": ["Resolved by Authority"],
    "Escalated": ["Assigned", "In Progress", "Resolved by Authority"],
    "Reopened": ["Assigned", "In Progress", "Resolved by Authority"],
    "Resolved by Authority": [],
    "Confirmed by Citizen": [],
}

ACTIVE_ESCALATABLE_STATUSES = {"Registered", "Assigned", "In Progress", "Escalated", "Reopened"}


def hash_phone(phone: str) -> str:
    """Hash citizen phone number with configured salt so raw numbers are never stored."""
    normalized = "".join(ch for ch in phone if ch.isdigit())
    return hashlib.sha256(f"{settings.salt_secret}:{normalized}".encode("utf-8")).hexdigest()


def get_authority_title(level: int) -> str:
    return ESCALATION_LEVELS.get(level, "Ward Officer")


def generate_public_id(db: Session, year: int) -> str:
    """Generate sequential complaint ID in format AS-YYYY-NNNN."""
    prefix = f"AS-{year}-"
    existing = (
        db.query(Complaint.public_id)
        .filter(Complaint.public_id.like(f"{prefix}%"))
        .all()
    )
    max_seq = 0
    for (pid,) in existing:
        try:
            seq = int(pid.split("-")[-1])
            if seq > max_seq:
                max_seq = seq
        except ValueError:
            continue
    return f"{prefix}{max_seq + 1:04d}"


def log_event(
    db: Session,
    complaint: Complaint,
    event_type: str,
    actor_type: str,
    actor_name: str,
    message: str,
) -> ComplaintEvent:
    now = get_now(db)
    event = ComplaintEvent(
        complaint_id=complaint.id,
        event_type=event_type,
        actor_type=actor_type,
        actor_name=actor_name,
        message=message,
        created_at=now,
    )
    db.add(event)
    return event


def get_sla_for_category(db: Session, category: str) -> Tuple[Department, int]:
    """Return (Department, resolution_hours) for a category, falling back to 'Other'."""
    canonical = category if category in CATEGORY_CONFIG else "Other"
    rule = db.query(SLARule).filter(SLARule.category == canonical).first()
    if rule:
        return rule.department, rule.resolution_hours

    dept_name, hours = CATEGORY_CONFIG[canonical]
    dept = db.query(Department).filter(Department.name == dept_name).first()
    if not dept:
        dept = Department(name=dept_name, description=f"{dept_name} Department")
        db.add(dept)
        db.flush()
    return dept, hours


def create_complaint(
    db: Session,
    citizen: Citizen,
    category: str,
    description: str,
    original_transcript: str,
    language: str,
    location_text: str,
    landmark: Optional[str] = None,
    duration_text: Optional[str] = None,
    urgency: str = "normal",
) -> Complaint:
    """Register a new complaint, assign department & SLA, and log creation."""
    now = get_now(db)
    canonical_cat = category if category in CATEGORY_CONFIG else "Other"
    dept, sla_hours = get_sla_for_category(db, canonical_cat)
    public_id = generate_public_id(db, now.year)

    complaint = Complaint(
        public_id=public_id,
        citizen_id=citizen.id,
        category=canonical_cat,
        description=description,
        original_transcript=original_transcript,
        language=language,
        location_text=location_text,
        landmark=landmark,
        duration_text=duration_text,
        urgency=urgency,
        status="Registered",
        department_id=dept.id,
        escalation_level=1,
        is_critical_overdue=False,
        created_at=now,
        due_at=now + timedelta(hours=sla_hours),
    )
    db.add(complaint)
    db.flush()

    log_event(
        db,
        complaint,
        event_type="registered",
        actor_type="citizen",
        actor_name=citizen.name or "Citizen",
        message=f"Complaint {public_id} registered under {canonical_cat}, assigned to {dept.name} (Ward Officer). SLA: {sla_hours}h.",
    )
    db.commit()
    db.refresh(complaint)
    return complaint


def update_complaint_status(
    db: Session,
    complaint: Complaint,
    new_status: str,
    actor_name: str,
    note: Optional[str] = None,
) -> Complaint:
    """Authority-only status transition enforcing the Honesty Rule."""
    if new_status not in VALID_STATUSES:
        raise ValueError(f"Invalid status: {new_status}")

    allowed = AUTHORITY_ALLOWED_TRANSITIONS.get(complaint.status, [])
    if new_status not in allowed:
        raise ValueError(f"Cannot transition from {complaint.status} to {new_status}")

    now = get_now(db)
    old_status = complaint.status
    complaint.status = new_status
    if new_status == "Resolved by Authority":
        complaint.resolved_at = now
        complaint.is_critical_overdue = False

    msg = f"Status changed from {old_status} to {new_status}."
    if note:
        msg += f" Note: {note}"

    log_event(
        db,
        complaint,
        event_type="status_update",
        actor_type="authority",
        actor_name=actor_name,
        message=msg,
    )
    db.commit()
    db.refresh(complaint)
    return complaint


def record_citizen_feedback(
    db: Session,
    complaint: Complaint,
    fixed: bool,
    comment: Optional[str] = None,
    actor_name: str = "Citizen",
) -> Complaint:
    """Record citizen feedback on a resolved complaint. If not fixed, reopen and escalate."""
    if complaint.status != "Resolved by Authority":
        raise ValueError("Citizen feedback can only be submitted when status is 'Resolved by Authority'.")

    now = get_now(db)
    complaint.citizen_confirmed = fixed
    complaint.feedback = comment

    if fixed:
        complaint.status = "Confirmed by Citizen"
        msg = "Citizen confirmed the issue is fixed."
        if comment:
            msg += f" Feedback: {comment}"
        log_event(
            db,
            complaint,
            event_type="citizen_confirmed",
            actor_type="citizen",
            actor_name=actor_name,
            message=msg,
        )
    else:
        # Reopen and escalate to higher level (max 3)
        _, original_hours = get_sla_for_category(db, complaint.category)
        new_level = min(3, complaint.escalation_level + 1)
        complaint.escalation_level = new_level
        complaint.status = "Reopened"
        complaint.resolved_at = None
        complaint.due_at = now + timedelta(hours=max(1.0, original_hours * 0.5))
        if new_level == 3:
            complaint.is_critical_overdue = False  # Fresh reopened deadline at level 3

        msg = (
            f"Citizen reported the issue is NOT fixed. Complaint reopened and escalated to "
            f"Level {new_level} ({get_authority_title(new_level)})."
        )
        if comment:
            msg += f" Comment: {comment}"
        log_event(
            db,
            complaint,
            event_type="reopened",
            actor_type="citizen",
            actor_name=actor_name,
            message=msg,
        )

    db.commit()
    db.refresh(complaint)
    return complaint


def check_and_escalate_overdue(db: Session) -> List[Complaint]:
    """
    Check all active complaints against the virtual clock.
    When due_at < now:
      - Raise escalation_level by 1 (max 3)
      - Set status to 'Escalated'
      - Set new deadline to 50% of original SLA hours
      - At level 3, if already at level 3 and overdue, flag as Critical Overdue
      - Log every escalation in complaint_events
    """
    now = get_now(db)
    overdue_complaints = (
        db.query(Complaint)
        .filter(
            Complaint.status.in_(ACTIVE_ESCALATABLE_STATUSES),
            Complaint.due_at < now,
        )
        .all()
    )

    escalated: List[Complaint] = []
    for complaint in overdue_complaints:
        _, original_hours = get_sla_for_category(db, complaint.category)
        half_hours = max(1.0, original_hours * 0.5)

        if complaint.escalation_level < 3:
            old_level = complaint.escalation_level
            complaint.escalation_level = old_level + 1
            complaint.status = "Escalated"
            complaint.due_at = now + timedelta(hours=half_hours)
            if complaint.escalation_level == 3:
                complaint.is_critical_overdue = True

            log_event(
                db,
                complaint,
                event_type="escalated",
                actor_type="system",
                actor_name="Escalation Engine",
                message=(
                    f"Deadline passed. Escalated from Level {old_level} ({get_authority_title(old_level)}) "
                    f"to Level {complaint.escalation_level} ({get_authority_title(complaint.escalation_level)}). "
                    f"New deadline: {half_hours:.0f}h."
                ),
            )
            escalated.append(complaint)
        else:
            # Already at Level 3 (Commissioner)
            if not complaint.is_critical_overdue:
                complaint.is_critical_overdue = True
                complaint.status = "Escalated"
                log_event(
                    db,
                    complaint,
                    event_type="critical_overdue",
                    actor_type="system",
                    actor_name="Escalation Engine",
                    message="Complaint at Level 3 (Commissioner) exceeded deadline. Flagged as Critical Overdue.",
                )
                escalated.append(complaint)

    if escalated:
        db.commit()
    return escalated
