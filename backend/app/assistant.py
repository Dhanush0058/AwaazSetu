from dataclasses import dataclass, field
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from app.business_rules import (
    check_and_escalate_overdue,
    create_complaint,
    get_authority_title,
    get_sla_for_category,
    record_citizen_feedback,
)
from app.llm_service import STATUS_KEYWORDS, extract_utterance
from app.models import Citizen, Complaint
from app.schemas import AssistantResponse, ComplaintOut
from app.templates import get_template


@dataclass
class ConversationSession:
    session_id: str
    citizen_id: int
    language: str = "en-IN"
    state: str = "greeting"  # greeting, collecting, confirming, registered, awaiting_feedback
    draft: Dict[str, Optional[str]] = field(
        default_factory=lambda: {
            "category": None,
            "description": None,
            "original_transcript": "",
            "location_text": None,
            "landmark": None,
            "duration_text": None,
            "urgency": "normal",
        }
    )
    expected_field: Optional[str] = None
    questions_asked: int = 0
    unclear_count: int = 0
    feedback_complaint_id: Optional[int] = None


# In-memory session store for prototype conversation state
SESSIONS: Dict[str, ConversationSession] = {}


def get_or_create_session(session_id: str, citizen_id: int, language: str) -> ConversationSession:
    sess = SESSIONS.get(session_id)
    if not sess:
        sess = ConversationSession(session_id=session_id, citizen_id=citizen_id, language=language)
        SESSIONS[session_id] = sess
    else:
        sess.language = language
        sess.citizen_id = citizen_id
    return sess


def reset_session(session_id: str) -> None:
    SESSIONS.pop(session_id, None)


def _to_complaint_out(c: Complaint) -> ComplaintOut:
    return ComplaintOut(
        id=c.id,
        public_id=c.public_id,
        citizen_id=c.citizen_id,
        category=c.category,
        description=c.description,
        original_transcript=c.original_transcript,
        language=c.language,
        location_text=c.location_text,
        landmark=c.landmark,
        duration_text=c.duration_text,
        urgency=c.urgency,
        status=c.status,
        department_id=c.department_id,
        department_name=c.department.name if c.department else None,
        escalation_level=c.escalation_level,
        authority_title=get_authority_title(c.escalation_level),
        is_critical_overdue=c.is_critical_overdue,
        created_at=c.created_at,
        due_at=c.due_at,
        resolved_at=c.resolved_at,
        citizen_confirmed=c.citizen_confirmed,
        feedback=c.feedback,
        events=c.events,
    )


def _unclear_part_label(expected_field: Optional[str]) -> str:
    if expected_field == "location_text":
        return "the area or landmark"
    if expected_field == "duration_text":
        return "how long this has been happening"
    return "your problem"


def _next_missing_field(draft: Dict[str, Optional[str]]) -> Optional[str]:
    if not draft.get("category"):
        return "category"
    if not draft.get("location_text"):
        return "location_text"
    if not draft.get("duration_text"):
        return "duration_text"
    return None


def _build_confirm_reply(sess: ConversationSession) -> str:
    dur = sess.draft.get("duration_text")
    duration_part = f", for {dur}" if dur else ""
    return get_template(
        sess.language,
        "confirm",
        category=sess.draft.get("category") or "Other",
        location=sess.draft.get("location_text") or "your area",
        duration_part=duration_part,
    )


def handle_message(
    db: Session,
    session_id: str,
    citizen: Citizen,
    language: str,
    text: str,
    speech_confidence: Optional[float] = 1.0,
    is_voice: bool = True,
    consent_to_submit: Optional[bool] = None,
) -> AssistantResponse:
    sess = get_or_create_session(session_id, citizen.id, language)
    cleaned = text.strip()
    words = cleaned.split()

    # Single-word yes/no is valid during confirmation or feedback, and single-word status queries are valid
    allow_single_word = sess.state in ("confirming", "awaiting_feedback") or any(
        kw in cleaned.lower() for kw in STATUS_KEYWORDS
    )
    is_too_short = len(cleaned) == 0 or (len(words) < 2 and not allow_single_word)
    is_low_conf = speech_confidence is not None and speech_confidence < 0.45

    if is_voice and (is_too_short or is_low_conf):
        sess.unclear_count += 1
        if sess.unclear_count >= 2:
            return AssistantResponse(
                session_id=session_id,
                state=sess.state,
                reply_text=get_template(language, "unclear_switch_text"),
                language=language,
                draft=sess.draft,
                switch_to_text=True,
                unclear_count=sess.unclear_count,
            )
        part = _unclear_part_label(sess.expected_field)
        return AssistantResponse(
            session_id=session_id,
            state=sess.state,
            reply_text=get_template(language, "unclear_repeat", part=part),
            language=language,
            draft=sess.draft,
            unclear_count=sess.unclear_count,
        )

    # Reset unclear counter on valid input
    sess.unclear_count = 0

    # Handle feedback state ("Has the problem actually been fixed?")
    if sess.state == "awaiting_feedback" and sess.feedback_complaint_id:
        extracted = extract_utterance(cleaned, language)
        complaint = db.query(Complaint).filter(Complaint.id == sess.feedback_complaint_id).first()
        if not complaint or complaint.status != "Resolved by Authority":
            sess.state = "greeting"
            sess.feedback_complaint_id = None
        else:
            if extracted.intent == "confirm_yes":
                updated = record_citizen_feedback(db, complaint, fixed=True, actor_name=citizen.name or "Citizen")
                sess.state = "greeting"
                sess.feedback_complaint_id = None
                return AssistantResponse(
                    session_id=session_id,
                    state="registered",
                    reply_text=get_template(language, "feedback_confirmed", public_id=updated.public_id),
                    language=language,
                    complaint=_to_complaint_out(updated),
                )
            if extracted.intent == "confirm_no":
                updated = record_citizen_feedback(
                    db, complaint, fixed=False, comment=cleaned, actor_name=citizen.name or "Citizen"
                )
                sess.state = "greeting"
                sess.feedback_complaint_id = None
                return AssistantResponse(
                    session_id=session_id,
                    state="registered",
                    reply_text=get_template(
                        language,
                        "feedback_reopened",
                        public_id=updated.public_id,
                        authority_level=get_authority_title(updated.escalation_level),
                    ),
                    language=language,
                    complaint=_to_complaint_out(updated),
                )

    # Extract structured fields from user utterance
    extracted = extract_utterance(cleaned, language, expected_field=sess.expected_field)

    # Handle status tracking intent at any point (except mid-confirmation yes/no)
    if extracted.intent == "check_status" and sess.state != "confirming":
        check_and_escalate_overdue(db)
        latest = (
            db.query(Complaint)
            .filter(Complaint.citizen_id == citizen.id)
            .order_by(Complaint.created_at.desc())
            .first()
        )
        if not latest:
            return AssistantResponse(
                session_id=session_id,
                state="greeting",
                reply_text=get_template(language, "no_complaints"),
                language=language,
            )

        # Honesty rule: only ask feedback if authority marked it Resolved by Authority
        if latest.status == "Resolved by Authority":
            sess.state = "awaiting_feedback"
            sess.feedback_complaint_id = latest.id
            return AssistantResponse(
                session_id=session_id,
                state="awaiting_feedback",
                reply_text=get_template(language, "feedback_ask", public_id=latest.public_id),
                language=language,
                complaint=_to_complaint_out(latest),
                action_buttons=["yes", "no"],
            )

        summary = get_template(
            language,
            "status_summary",
            public_id=latest.public_id,
            category=latest.category,
            status=latest.status,
            department=latest.department.name if latest.department else "Assigned Department",
            authority_level=get_authority_title(latest.escalation_level),
            due_at=latest.due_at.strftime("%d %b, %I:%M %p"),
        )
        if latest.status == "Escalated":
            esc_notice = get_template(language, "escalated_notice", public_id=latest.public_id)
            summary = f"{esc_notice} {summary}"

        return AssistantResponse(
            session_id=session_id,
            state="tracking",
            reply_text=summary,
            language=language,
            complaint=_to_complaint_out(latest),
        )

    # Handle confirmation state
    if sess.state == "confirming":
        if extracted.intent == "confirm_yes":
            if consent_to_submit is False:
                return AssistantResponse(
                    session_id=session_id,
                    state="confirming",
                    reply_text=get_template(language, "consent_needed"),
                    language=language,
                    draft=sess.draft,
                    requires_consent=True,
                    action_buttons=["yes", "no", "edit"],
                )

            complaint = create_complaint(
                db=db,
                citizen=citizen,
                category=sess.draft.get("category") or "Other",
                description=sess.draft.get("description") or sess.draft.get("original_transcript") or "Civic issue",
                original_transcript=sess.draft.get("original_transcript") or cleaned,
                language=language,
                location_text=sess.draft.get("location_text") or "Unspecified area",
                landmark=sess.draft.get("landmark"),
                duration_text=sess.draft.get("duration_text"),
                urgency=sess.draft.get("urgency") or "normal",
            )
            _, sla_hours = get_sla_for_category(db, complaint.category)
            reply = get_template(
                language,
                "registered",
                public_id=complaint.public_id,
                department=complaint.department.name if complaint.department else "Assigned Department",
                sla_hours=sla_hours,
            )
            reset_session(session_id)
            return AssistantResponse(
                session_id=session_id,
                state="registered",
                reply_text=reply,
                language=language,
                complaint=_to_complaint_out(complaint),
            )

        if extracted.intent == "confirm_no":
            sess.state = "collecting"
            sess.expected_field = "category"
            return AssistantResponse(
                session_id=session_id,
                state="collecting",
                reply_text=get_template(language, "cancelled"),
                language=language,
                draft=sess.draft,
            )

    # Collecting / Greeting state: merge extracted info into draft
    sess.state = "collecting"
    prev_transcript = sess.draft.get("original_transcript") or ""
    sess.draft["original_transcript"] = f"{prev_transcript} {cleaned}".strip()

    if extracted.category and not sess.draft.get("category"):
        sess.draft["category"] = extracted.category
    if extracted.description:
        if not sess.draft.get("description"):
            sess.draft["description"] = extracted.description
        elif sess.expected_field is None:
            sess.draft["description"] = f"{sess.draft['description']}. {extracted.description}"
    if extracted.location_text and (not sess.draft.get("location_text") or sess.expected_field == "location_text"):
        sess.draft["location_text"] = extracted.location_text
        sess.draft["landmark"] = extracted.landmark or extracted.location_text
    if extracted.duration_text and (not sess.draft.get("duration_text") or sess.expected_field == "duration_text"):
        sess.draft["duration_text"] = extracted.duration_text
    if extracted.urgency in ("high", "critical"):
        sess.draft["urgency"] = extracted.urgency

    # Ensure description is populated if category was found
    if sess.draft.get("category") and not sess.draft.get("description"):
        sess.draft["description"] = sess.draft["original_transcript"]

    missing = _next_missing_field(sess.draft)
    if missing and sess.questions_asked < 3:
        sess.expected_field = missing
        sess.questions_asked += 1
        key_map = {
            "category": "ask_problem",
            "location_text": "ask_location",
            "duration_text": "ask_duration",
        }
        return AssistantResponse(
            session_id=session_id,
            state="collecting",
            reply_text=get_template(language, key_map[missing]),
            language=language,
            draft=sess.draft,
        )

    # Ready for confirmation
    sess.state = "confirming"
    sess.expected_field = None
    return AssistantResponse(
        session_id=session_id,
        state="confirming",
        reply_text=_build_confirm_reply(sess),
        language=language,
        draft=sess.draft,
        action_buttons=["yes", "no", "edit"],
    )
