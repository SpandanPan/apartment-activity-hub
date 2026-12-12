"""Reminder sweep: run every few minutes (see main.py) or on demand via the admin API.

Sends, at most once each (dedupe keys):
* class_today   - classes starting within the next N minutes (default 2h)
* fee_due       - a fee due tomorrow
* fee_overdue   - an unpaid fee 3 days past due (once)
"""

import calendar
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    Activity, Batch, Child, ClassSession, CoachProfile, Enrollment, Invoice, ParentChild, User,
)
from app.models.enums import EnrollmentStatus, InvoiceStatus, SessionStatus
from app.schemas.common import to_rupees
from app.services.billing import invoice_balance_paise
from app.services.messaging import enqueue, flush

ACTIVE = (EnrollmentStatus.ACTIVE, EnrollmentStatus.TRIAL)


def _ampm(t: time) -> str:
    return t.strftime("%I:%M %p").lstrip("0").replace(":00", "")


def _guardians(db: Session, child_id: str) -> list[User]:
    return list(db.scalars(select(User).join(ParentChild, ParentChild.parent_id == User.id)
                           .where(ParentChild.child_id == child_id)))


def class_today(db: Session, now: datetime) -> int:
    lead = timedelta(minutes=get_settings().class_reminder_lead_minutes)
    n = 0
    for sess, batch, act in db.execute(
            select(ClassSession, Batch, Activity.name).join(Batch, Batch.id == ClassSession.batch_id)
            .join(Activity, Activity.id == Batch.activity_id)
            .where(ClassSession.session_date == now.date(), ClassSession.status == SessionStatus.SCHEDULED,
                   ClassSession.start_time.is_not(None))):
        start = datetime.combine(now.date(), sess.start_time, tzinfo=now.tzinfo)
        if not (now <= start <= now + lead):
            continue
        for enr in db.scalars(select(Enrollment).where(Enrollment.batch_id == batch.id, Enrollment.status.in_(ACTIVE),
                                                       Enrollment.start_date <= now.date())):
            child = db.get(Child, enr.child_id)
            for parent in _guardians(db, child.id):
                body = (f"Reminder: {child.full_name.split()[0]}'s {act} class ({batch.name}) is today at "
                        f"{_ampm(sess.start_time)}{', ' + batch.venue if batch.venue else ''}. "
                        "Can't make it? Let the coach know in Activity Hub.")
                if enqueue(db, parent, "class_today", body, f"class:{sess.id}:{parent.id}"):
                    n += 1
    return n


def fees(db: Session, today: date) -> int:
    n = 0
    for inv in db.scalars(select(Invoice).where(Invoice.status == InvoiceStatus.ISSUED,
                                                Invoice.due_date.in_([today + timedelta(days=1), today - timedelta(days=3)]))):
        bal = invoice_balance_paise(db, inv)
        if bal <= 0:
            continue
        child = db.get(Child, inv.child_id)
        coach = db.get(CoachProfile, inv.coach_id)
        overdue = inv.due_date < today
        kind = "fee_overdue" if overdue else "fee_due"
        for parent in _guardians(db, child.id):
            body = (f"{'Overdue' if overdue else 'Due tomorrow'}: ₹{to_rupees(bal):,.0f} for {child.full_name.split()[0]}'s "
                    f"{inv.description} ({coach.display_name}). Pay by UPI from Activity Hub and upload the screenshot.")
            if enqueue(db, parent, kind, body, f"{kind}:{inv.id}:{parent.id}"):
                n += 1
    return n


def run(db: Session, now: datetime | None = None) -> dict:
    tz = ZoneInfo(get_settings().timezone)
    now = now.astimezone(tz) if now else datetime.now(tz)
    queued = {"class_today": class_today(db, now), "fees": fees(db, now.date())}
    db.flush()
    sent = flush(db)
    return {"queued": queued, **sent}


def cancellation_messages(db: Session, sess: ClassSession, batch: Batch) -> None:
    act = db.get(Activity, batch.activity_id).name
    when = f"{calendar.day_abbr[sess.session_date.weekday()]} {sess.session_date:%d %b}"
    for enr in db.scalars(select(Enrollment).where(Enrollment.batch_id == batch.id, Enrollment.status.in_(ACTIVE))):
        child = db.get(Child, enr.child_id)
        for parent in _guardians(db, child.id):
            body = (f"Class cancelled: {child.full_name.split()[0]}'s {act} on {when}"
                    f"{' (' + sess.cancellation_reason + ')' if sess.cancellation_reason else ''}. "
                    "It will not be counted against your package.")
            enqueue(db, parent, "class_cancelled", body, f"cancel:{sess.id}:{parent.id}")


def announcement_messages(db: Session, parents: set[str], coach_name: str, title: str, body: str, ann_id: str) -> None:
    for pid in parents:
        parent = db.get(User, pid)
        enqueue(db, parent, "announcement", f"{coach_name}: {title}\n{body}", f"ann:{ann_id}:{pid}")
