from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class Citizen(Base):
    __tablename__ = "citizens"

    id = Column(Integer, primary_key=True, index=True)
    phone_hash = Column(String(128), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=True)
    language = Column(String(16), nullable=False, default="en-IN")
    consent_given = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    complaints = relationship("Complaint", back_populates="citizen", cascade="all, delete-orphan")


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(String(255), nullable=True)

    sla_rules = relationship("SLARule", back_populates="department")
    complaints = relationship("Complaint", back_populates="department")
    authorities = relationship("Authority", back_populates="department")


class Authority(Base):
    __tablename__ = "authorities"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    role_title = Column(String(80), nullable=False)
    level = Column(Integer, nullable=False)  # 1: Ward Officer, 2: Municipal Engineer, 3: Commissioner
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    passcode_hash = Column(String(128), nullable=False)

    department = relationship("Department", back_populates="authorities")


class SLARule(Base):
    __tablename__ = "sla_rules"

    id = Column(Integer, primary_key=True, index=True)
    category = Column(String(80), unique=True, nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    resolution_hours = Column(Integer, nullable=False)

    department = relationship("Department", back_populates="sla_rules")


class Complaint(Base):
    __tablename__ = "complaints"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(String(20), unique=True, nullable=False, index=True)
    citizen_id = Column(Integer, ForeignKey("citizens.id"), nullable=False)
    category = Column(String(80), nullable=False, index=True)
    description = Column(Text, nullable=False)
    original_transcript = Column(Text, nullable=False)
    language = Column(String(16), nullable=False, default="en-IN")
    location_text = Column(String(255), nullable=False)
    landmark = Column(String(255), nullable=True)
    duration_text = Column(String(120), nullable=True)
    urgency = Column(String(32), nullable=False, default="normal")
    status = Column(String(40), nullable=False, default="Registered", index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    escalation_level = Column(Integer, nullable=False, default=1)
    is_critical_overdue = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False)
    due_at = Column(DateTime, nullable=False)
    resolved_at = Column(DateTime, nullable=True)
    citizen_confirmed = Column(Boolean, nullable=True)
    feedback = Column(Text, nullable=True)

    citizen = relationship("Citizen", back_populates="complaints")
    department = relationship("Department", back_populates="complaints")
    events = relationship(
        "ComplaintEvent",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintEvent.created_at.asc()",
    )


class ComplaintEvent(Base):
    __tablename__ = "complaint_events"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id"), nullable=False, index=True)
    event_type = Column(String(40), nullable=False)
    actor_type = Column(String(32), nullable=False)  # citizen, assistant, authority, system
    actor_name = Column(String(120), nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False)

    complaint = relationship("Complaint", back_populates="events")


class SystemState(Base):
    __tablename__ = "system_state"

    key = Column(String(64), primary_key=True)
    value = Column(String(255), nullable=False)
