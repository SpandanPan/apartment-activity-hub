"""Attendance and class-credit arithmetic. All numbers the AI layer quotes come from here."""

from dataclasses import asdict, dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Attendance, ClassSession, Enrollment, Invoice
from app.models.enums import AttendanceStatus, InvoiceStatus, SessionStatus

CONSUMES_CREDIT = {AttendanceStatus.PRESENT, AttendanceStatus.ABSENT}


@dataclass
class EnrollmentStats:
    enrollment_id: str
    scheduled: int  # all sessions in range (any status)
    conducted: int
    cancelled: int
    upcoming: int
    present: int
    absent: int
    excused: int
    unmarked: int  # conducted sessions with no record for this child
    attendance_pct: float | None
    credits_purchased: int | None
    credits_used: int
    remaining: int | None
    remaining_basis: str  # "package" | "scheduled_this_month"

    def as_dict(self) -> dict:
        return asdict(self)


def _pct(present: int, absent: int, excused: int) -> float | None:
    total = present + absent + excused
    return round(100 * present / total, 1) if total else None


def enrollment_stats(db: Session, enrollment: Enrollment, start: date | None = None,
                     end: date | None = None, today: date | None = None) -> EnrollmentStats:
    today = today or date.today()
    q = select(ClassSession).where(ClassSession.batch_id == enrollment.batch_id,
                                   ClassSession.session_date >= enrollment.start_date)
    if enrollment.end_date:
        q = q.where(ClassSession.session_date <= enrollment.end_date)
    sessions = list(db.scalars(q))
    records = {
        a.session_id: a for a in db.scalars(select(Attendance).where(Attendance.enrollment_id == enrollment.id))
    }

    def in_range(s: ClassSession) -> bool:
        return (start is None or s.session_date >= start) and (end is None or s.session_date <= end)

    ranged = [s for s in sessions if in_range(s)]
    conducted = [s for s in ranged if s.status == SessionStatus.CONDUCTED]
    counts = {st: 0 for st in AttendanceStatus}
    unmarked = 0
    for s in conducted:
        rec = records.get(s.id)
        if rec:
            counts[AttendanceStatus(rec.status)] += 1
        else:
            unmarked += 1

    # Credits are lifetime figures for the enrollment, independent of the date range.
    purchased = db.scalars(select(Invoice.classes_included).where(
        Invoice.enrollment_id == enrollment.id, Invoice.status == InvoiceStatus.ISSUED,
        Invoice.classes_included.is_not(None))).all()
    credits_purchased = sum(purchased) if purchased else None
    used = sum(1 for s in sessions if s.status == SessionStatus.CONDUCTED
               and (r := records.get(s.id)) and r.status in CONSUMES_CREDIT)

    if credits_purchased is not None:
        remaining, basis = max(credits_purchased - used, 0), "package"
    else:
        month_end = date(today.year + (today.month == 12), today.month % 12 + 1, 1)
        remaining = sum(1 for s in sessions if s.status == SessionStatus.SCHEDULED
                        and today <= s.session_date < month_end)
        basis = "scheduled_this_month"

    return EnrollmentStats(
        enrollment_id=enrollment.id,
        scheduled=len(ranged),
        conducted=len(conducted),
        cancelled=sum(1 for s in ranged if s.status == SessionStatus.CANCELLED),
        upcoming=sum(1 for s in ranged if s.status == SessionStatus.SCHEDULED and s.session_date >= today),
        present=counts[AttendanceStatus.PRESENT],
        absent=counts[AttendanceStatus.ABSENT],
        excused=counts[AttendanceStatus.EXCUSED],
        unmarked=unmarked,
        attendance_pct=_pct(counts[AttendanceStatus.PRESENT], counts[AttendanceStatus.ABSENT],
                            counts[AttendanceStatus.EXCUSED]),
        credits_purchased=credits_purchased,
        credits_used=used,
        remaining=remaining,
        remaining_basis=basis,
    )


def consecutive_absences(db: Session, enrollment: Enrollment) -> int:
    """Count of the most recent conducted sessions in a row where the child was absent/excused/unmarked."""
    sessions = db.scalars(select(ClassSession).where(
        ClassSession.batch_id == enrollment.batch_id, ClassSession.status == SessionStatus.CONDUCTED,
        ClassSession.session_date >= enrollment.start_date).order_by(ClassSession.session_date.desc())).all()
    records = {a.session_id: a.status for a in
               db.scalars(select(Attendance).where(Attendance.enrollment_id == enrollment.id))}
    streak = 0
    for s in sessions:
        if records.get(s.id) == AttendanceStatus.PRESENT:
            break
        streak += 1
    return streak
