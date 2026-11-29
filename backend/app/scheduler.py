from apscheduler.schedulers.background import BackgroundScheduler

from app.business_rules import check_and_escalate_overdue
from app.database import SessionLocal

scheduler = BackgroundScheduler()


def run_escalation_job() -> None:
    """Periodic job that checks overdue complaints against the virtual clock."""
    db = SessionLocal()
    try:
        check_and_escalate_overdue(db)
    finally:
        db.close()


def start_scheduler() -> None:
    if not scheduler.running:
        scheduler.add_job(run_escalation_job, "interval", seconds=30, id="escalation_check", replace_existing=True)
        scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
