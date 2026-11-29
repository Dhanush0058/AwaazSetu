from contextlib import asynccontextmanager
import os
import tempfile
from typing import List, Optional

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.assistant import handle_message, reset_session
from app.business_rules import (
    check_and_escalate_overdue,
    get_authority_title,
    hash_phone,
    record_citizen_feedback,
    update_complaint_status,
)
from app.clock import advance_time, get_now, get_offset_hours
from app.config import settings
from app.database import Base, SessionLocal, engine, get_db
from app.models import Authority, Citizen, Complaint
from app.scheduler import start_scheduler, stop_scheduler
from app.schemas import (
    AssistantMessageRequest,
    AssistantResponse,
    AuthorityLoginRequest,
    AuthorityOut,
    CitizenLoginRequest,
    CitizenOut,
    ComplaintOut,
    FeedbackRequest,
    SimulateTimeRequest,
    StatusUpdateRequest,
)
from app.seed import _hash_passcode, seed_database
from app.templates import get_template


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(title="AwaazSetu API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _serialize_complaint(c: Complaint) -> ComplaintOut:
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


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    return {
        "status": "ok",
        "virtual_now": get_now(db).isoformat(),
        "virtual_offset_hours": get_offset_hours(db),
    }


# --- Citizen Auth & Privacy ---

@app.post("/api/citizens/login", response_model=CitizenOut)
def citizen_login(req: CitizenLoginRequest, db: Session = Depends(get_db)):
    if not req.consent_given:
        raise HTTPException(status_code=400, detail="Consent is required before saving personal data.")
    ph = hash_phone(req.phone)
    citizen = db.query(Citizen).filter(Citizen.phone_hash == ph).first()
    if not citizen:
        citizen = Citizen(
            phone_hash=ph,
            name=req.name,
            language=req.language,
            consent_given=True,
            created_at=get_now(db),
        )
        db.add(citizen)
        db.commit()
        db.refresh(citizen)
    else:
        citizen.language = req.language
        if req.name:
            citizen.name = req.name
        db.commit()
        db.refresh(citizen)
    return citizen


@app.get("/api/citizens/{citizen_id}", response_model=CitizenOut)
def get_citizen(citizen_id: int, db: Session = Depends(get_db)):
    citizen = db.query(Citizen).filter(Citizen.id == citizen_id).first()
    if not citizen:
        raise HTTPException(status_code=404, detail="Citizen not found")
    return citizen


@app.delete("/api/citizens/{citizen_id}")
def delete_citizen_data(citizen_id: int, db: Session = Depends(get_db)):
    citizen = db.query(Citizen).filter(Citizen.id == citizen_id).first()
    if not citizen:
        raise HTTPException(status_code=404, detail="Citizen not found")
    db.delete(citizen)
    db.commit()
    return {"deleted": True, "citizen_id": citizen_id}


# --- Authority Auth ---

@app.post("/api/authorities/login", response_model=AuthorityOut)
def authority_login(req: AuthorityLoginRequest, db: Session = Depends(get_db)):
    auth = db.query(Authority).filter(Authority.username == req.username).first()
    if not auth or auth.passcode_hash != _hash_passcode(req.passcode):
        raise HTTPException(status_code=401, detail="Invalid authority credentials")
    return auth


# --- Assistant Conversation ---

@app.get("/api/assistant/greeting")
def assistant_greeting(language: str = "en-IN"):
    return {"language": language, "reply_text": get_template(language, "greeting")}


@app.post("/api/assistant/message", response_model=AssistantResponse)
def assistant_message(req: AssistantMessageRequest, db: Session = Depends(get_db)):
    citizen = db.query(Citizen).filter(Citizen.id == req.citizen_id).first()
    if not citizen:
        raise HTTPException(status_code=404, detail="Citizen not found")
    return handle_message(
        db=db,
        session_id=req.session_id,
        citizen=citizen,
        language=req.language,
        text=req.text,
        speech_confidence=req.speech_confidence,
        is_voice=req.is_voice,
        consent_to_submit=req.consent_to_submit,
    )


@app.post("/api/assistant/reset")
def assistant_reset(session_id: str):
    reset_session(session_id)
    return {"reset": True}


# --- Optional Whisper STT Endpoint ---

@app.post("/api/stt")
async def speech_to_text(file: UploadFile = File(...), language: str = "en-IN"):
    """Optional Whisper STT endpoint; returns 501 if Whisper is not enabled/installed."""
    if not settings.enable_whisper:
        raise HTTPException(
            status_code=501,
            detail="Server-side Whisper STT is disabled. Set ENABLE_WHISPER=true and install openai-whisper or faster-whisper.",
        )
    try:
        import whisper  # type: ignore
    except ImportError as exc:
        raise HTTPException(status_code=501, detail="Whisper package not installed on server.") from exc

    lang_code = language.split("-")[0]
    with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    try:
        model = whisper.load_model(settings.whisper_model)
        result = model.transcribe(tmp_path, language=lang_code)
        return {"text": result.get("text", "").strip(), "language": language}
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


# --- Complaints ---

@app.get("/api/complaints", response_model=List[ComplaintOut])
def list_complaints(
    citizen_id: Optional[int] = Query(default=None),
    category: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
    escalated_only: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    query = db.query(Complaint)
    if citizen_id is not None:
        query = query.filter(Complaint.citizen_id == citizen_id)
    if category:
        query = query.filter(Complaint.category == category)
    if status:
        query = query.filter(Complaint.status == status)
    if location:
        query = query.filter(Complaint.location_text.ilike(f"%{location}%"))
    if escalated_only:
        query = query.filter((Complaint.status == "Escalated") | (Complaint.escalation_level > 1))

    items = query.order_by(Complaint.created_at.desc()).all()
    return [_serialize_complaint(c) for c in items]


@app.get("/api/complaints/{public_id}", response_model=ComplaintOut)
def get_complaint(public_id: str, db: Session = Depends(get_db)):
    c = db.query(Complaint).filter(Complaint.public_id == public_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found")
    return _serialize_complaint(c)


@app.patch("/api/complaints/{public_id}/status", response_model=ComplaintOut)
def authority_update_status(public_id: str, req: StatusUpdateRequest, db: Session = Depends(get_db)):
    c = db.query(Complaint).filter(Complaint.public_id == public_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found")
    auth = db.query(Authority).filter(Authority.username == req.authority_username).first()
    if not auth:
        raise HTTPException(status_code=403, detail="Only authenticated authority officers can update status")
    try:
        updated = update_complaint_status(
            db, c, req.status, actor_name=f"{auth.name} ({auth.role_title})", note=req.note
        )
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err
    return _serialize_complaint(updated)


@app.post("/api/complaints/{public_id}/feedback", response_model=ComplaintOut)
def submit_feedback(public_id: str, req: FeedbackRequest, db: Session = Depends(get_db)):
    c = db.query(Complaint).filter(Complaint.public_id == public_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found")
    actor = c.citizen.name if c.citizen and c.citizen.name else "Citizen"
    try:
        updated = record_citizen_feedback(db, c, fixed=req.fixed, comment=req.comment, actor_name=actor)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err
    return _serialize_complaint(updated)


# --- Demo / Virtual Clock Controls ---

@app.post("/api/demo/simulate-time")
def simulate_time_passing(req: SimulateTimeRequest, db: Session = Depends(get_db)):
    new_now = advance_time(db, req.hours)
    escalated = check_and_escalate_overdue(db)
    return {
        "virtual_now": new_now.isoformat(),
        "advanced_hours": req.hours,
        "escalated_count": len(escalated),
        "escalated_ids": [c.public_id for c in escalated],
    }


@app.post("/api/demo/reset")
def reset_demo_data(db: Session = Depends(get_db)):
    seed_database(db, force_reset=True)
    return {"reset": True, "virtual_now": get_now(db).isoformat()}
