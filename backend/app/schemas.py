from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field


SupportedLanguage = Literal["en-IN", "hi-IN", "te-IN", "ta-IN", "kn-IN"]


class LLMExtraction(BaseModel):
    """Strict JSON schema returned by the backend LLM (and rule-based fallback)."""

    intent: Literal["report_complaint", "check_status", "confirm_yes", "confirm_no", "edit_request", "feedback", "unclear", "greeting", "other"] = "report_complaint"
    language_detected: str = "en-IN"
    category: Optional[str] = None
    description: Optional[str] = None
    location_text: Optional[str] = None
    landmark: Optional[str] = None
    duration_text: Optional[str] = None
    urgency: Literal["low", "normal", "high", "critical"] = "normal"
    missing_fields: List[str] = Field(default_factory=list)
    confidence: float = 0.85
    unclear_parts: List[str] = Field(default_factory=list)
    next_question: Optional[str] = None


class CitizenLoginRequest(BaseModel):
    phone: str
    language: str = "en-IN"
    name: Optional[str] = None
    consent_given: bool = True


class CitizenOut(BaseModel):
    id: int
    phone_hash: str
    name: Optional[str]
    language: str
    consent_given: bool
    created_at: datetime

    class Config:
        from_attributes = True


class AuthorityLoginRequest(BaseModel):
    username: str
    passcode: str


class AuthorityOut(BaseModel):
    id: int
    username: str
    name: str
    role_title: str
    level: int
    department_id: Optional[int]

    class Config:
        from_attributes = True


class ComplaintEventOut(BaseModel):
    id: int
    event_type: str
    actor_type: str
    actor_name: str
    message: str
    created_at: datetime

    class Config:
        from_attributes = True


class ComplaintOut(BaseModel):
    id: int
    public_id: str
    citizen_id: int
    category: str
    description: str
    original_transcript: str
    language: str
    location_text: str
    landmark: Optional[str]
    duration_text: Optional[str]
    urgency: str
    status: str
    department_id: int
    department_name: Optional[str] = None
    escalation_level: int
    authority_title: Optional[str] = None
    is_critical_overdue: bool
    created_at: datetime
    due_at: datetime
    resolved_at: Optional[datetime]
    citizen_confirmed: Optional[bool]
    feedback: Optional[str]
    events: List[ComplaintEventOut] = Field(default_factory=list)

    class Config:
        from_attributes = True


class StatusUpdateRequest(BaseModel):
    status: str
    authority_username: str
    note: Optional[str] = None


class FeedbackRequest(BaseModel):
    fixed: bool
    comment: Optional[str] = None
    citizen_id: Optional[int] = None


class AssistantMessageRequest(BaseModel):
    session_id: str
    citizen_id: int
    language: str = "en-IN"
    text: str
    speech_confidence: Optional[float] = 1.0
    is_voice: bool = True
    consent_to_submit: Optional[bool] = None


class AssistantResponse(BaseModel):
    session_id: str
    state: str
    reply_text: str
    language: str
    draft: Optional[dict] = None
    complaint: Optional[ComplaintOut] = None
    requires_consent: bool = False
    switch_to_text: bool = False
    unclear_count: int = 0
    action_buttons: List[str] = Field(default_factory=list)


class SimulateTimeRequest(BaseModel):
    hours: float = 49.0
