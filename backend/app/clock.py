from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.models import SystemState

VIRTUAL_OFFSET_KEY = "virtual_offset_hours"


def _utc_now() -> datetime:
    """Return naive UTC datetime for consistent SQLite storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_offset_hours(db: Session) -> float:
    row = db.query(SystemState).filter(SystemState.key == VIRTUAL_OFFSET_KEY).first()
    if not row:
        return 0.0
    try:
        return float(row.value)
    except ValueError:
        return 0.0


def get_now(db: Session) -> datetime:
    """Return current virtual time (UTC + virtual offset)."""
    offset = get_offset_hours(db)
    return _utc_now() + timedelta(hours=offset)


def advance_time(db: Session, hours: float) -> datetime:
    """Advance the virtual clock by `hours` and persist in SystemState."""
    current = get_offset_hours(db)
    new_offset = current + hours
    row = db.query(SystemState).filter(SystemState.key == VIRTUAL_OFFSET_KEY).first()
    if row:
        row.value = str(new_offset)
    else:
        db.add(SystemState(key=VIRTUAL_OFFSET_KEY, value=str(new_offset)))
    db.commit()
    return get_now(db)


def reset_clock(db: Session) -> datetime:
    """Reset virtual clock offset to 0."""
    row = db.query(SystemState).filter(SystemState.key == VIRTUAL_OFFSET_KEY).first()
    if row:
        row.value = "0.0"
        db.commit()
    return get_now(db)
