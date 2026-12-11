"""Grounded data tools. The assistant (rule-based or LLM) may only answer from these.

Each tool returns a JSON-serialisable dict. Permission scoping happens here:
parent tools only touch the caller's children, coach tools only the caller's batches.
"""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.periods import Period
from app.models import (
    Activity, Attendance, Batch, Child, ClassSession, CoachProfile, Enrollment, Invoice, ParentChild, Payment,
    PaymentAllocation, StudentProgress, User,
)
from app.models.enums import AttendanceStatus, EnrollmentStatus, InvoiceStatus, PaymentStatus, SessionStatus
from app.schemas.common import to_rupees
from app.services.attendance import consecutive_absences, enrollment_stats
from app.services.billing import invoice_out


def _f(x: Decimal) -> float:
    return float(x)


# ---------------------------------------------------------------- parent scope
class ParentScope:
    def __init__(self, db: Session, user: User, child_id: str | None = None, activity: str | None = None,
                 today: date | None = None):
        self.db, self.user, self.today = db, user, today or date.today()
        q = select(Child).join(ParentChild).where(ParentChild.parent_id == user.id)
        if child_id:
            q = q.where(Child.id == child_id)
        self.children = list(db.scalars(q.order_by(Child.full_name)))
        self.activity = activity

    def enrollments(self) -> list[tuple[Child, Enrollment, Batch, str, str]]:
        out = []
        for c in self.children:
            q = (select(Enrollment, Batch, Activity.name, CoachProfile.display_name)
                 .join(Batch, Batch.id == Enrollment.batch_id).join(Activity, Activity.id == Batch.activity_id)
                 .join(CoachProfile, CoachProfile.id == Batch.coach_id).where(Enrollment.child_id == c.id))
            if self.activity:
                q = q.where(Activity.name.ilike(self.activity))
            for e, b, act, coach in self.db.execute(q):
                out.append((c, e, b, act, coach))
        return out


def attendance_summary(scope: ParentScope, period: Period) -> dict:
    rows = []
    for child, enr, batch, act, coach in scope.enrollments():
        s = enrollment_stats(scope.db, enr, period.start, period.end, scope.today)
        rows.append({"child": child.full_name, "activity": act, "coach": coach, "batch": batch.name,
                     "conducted": s.conducted, "present": s.present, "absent": s.absent, "excused": s.excused,
                     "cancelled": s.cancelled, "unmarked": s.unmarked, "attendance_pct": s.attendance_pct,
                     "remaining": s.remaining, "remaining_basis": s.remaining_basis})
    return {"period": period.label, "rows": rows}


def remaining_classes(scope: ParentScope) -> dict:
    rows = []
    for child, enr, batch, act, coach in scope.enrollments():
        if enr.status not in (EnrollmentStatus.ACTIVE, EnrollmentStatus.TRIAL):
            continue
        s = enrollment_stats(scope.db, enr, today=scope.today)
        rows.append({"child": child.full_name, "activity": act, "coach": coach, "remaining": s.remaining,
                     "basis": s.remaining_basis, "credits_purchased": s.credits_purchased,
                     "credits_used": s.credits_used})
    return {"rows": rows}


def pending_payments(scope: ParentScope) -> dict:
    ids = [c.id for c in scope.children]
    invs = scope.db.scalars(select(Invoice).where(Invoice.child_id.in_(ids), Invoice.status == InvoiceStatus.ISSUED)
                            .order_by(Invoice.due_date))
    rows = []
    for inv in invs:
        o = invoice_out(scope.db, inv, scope.today)
        if o.balance > 0 and (not scope.activity or (o.activity or "").lower() == scope.activity.lower()):
            rows.append({"invoice": o.number, "child": o.child_name, "activity": o.activity,
                         "description": o.description, "balance": _f(o.balance), "due_date": str(o.due_date),
                         "overdue": o.is_overdue, "awaiting_coach_confirmation": _f(o.pending_verification)})
    return {"rows": rows, "total_due": round(sum(r["balance"] for r in rows), 2)}


def upcoming_classes(scope: ParentScope, limit: int = 5) -> dict:
    rows = []
    for child, enr, batch, act, coach in scope.enrollments():
        if enr.status not in (EnrollmentStatus.ACTIVE, EnrollmentStatus.TRIAL):
            continue
        for s in scope.db.scalars(select(ClassSession).where(
                ClassSession.batch_id == batch.id, ClassSession.status == SessionStatus.SCHEDULED,
                ClassSession.session_date >= scope.today).order_by(ClassSession.session_date).limit(limit)):
            rows.append({"child": child.full_name, "activity": act, "coach": coach, "date": str(s.session_date),
                         "start_time": s.start_time.strftime("%H:%M") if s.start_time else None,
                         "venue": batch.venue})
    rows.sort(key=lambda r: (r["date"], r["start_time"] or ""))
    return {"rows": rows[:limit * max(1, len(scope.children))]}


def spending(scope: ParentScope, period: Period) -> dict:
    ids = [c.id for c in scope.children]
    q = (select(PaymentAllocation.amount_paise, Payment.paid_on, Invoice.child_id, Activity.name)
         .join(Payment, Payment.id == PaymentAllocation.payment_id)
         .join(Invoice, Invoice.id == PaymentAllocation.invoice_id)
         .join(Enrollment, Enrollment.id == Invoice.enrollment_id).join(Batch, Batch.id == Enrollment.batch_id)
         .join(Activity, Activity.id == Batch.activity_id)
         .where(Invoice.child_id.in_(ids), Payment.status == PaymentStatus.VERIFIED))
    if period.start:
        q = q.where(Payment.paid_on >= period.start, Payment.paid_on <= period.end)
    if scope.activity:
        q = q.where(Activity.name.ilike(scope.activity))
    by_activity: dict[str, int] = {}
    total = 0
    for amt, _, _, act in scope.db.execute(q):
        by_activity[act] = by_activity.get(act, 0) + amt
        total += amt
    return {"period": period.label, "total": _f(to_rupees(total)),
            "by_activity": {k: _f(to_rupees(v)) for k, v in sorted(by_activity.items())},
            "note": "Counts coach-confirmed payments only"}


def cancelled_classes(scope: ParentScope, period: Period) -> dict:
    rows = []
    for child, enr, batch, act, coach in scope.enrollments():
        q = select(ClassSession).where(ClassSession.batch_id == batch.id,
                                       ClassSession.status == SessionStatus.CANCELLED)
        if period.start:
            q = q.where(ClassSession.session_date.between(period.start, period.end))
        for s in scope.db.scalars(q.order_by(ClassSession.session_date)):
            rows.append({"child": child.full_name, "activity": act, "date": str(s.session_date),
                         "reason": s.cancellation_reason})
    return {"period": period.label, "rows": rows}


def progress(scope: ParentScope, period: Period) -> dict:
    rows = []
    for child, enr, batch, act, coach in scope.enrollments():
        q = select(StudentProgress).where(StudentProgress.enrollment_id == enr.id)
        if period.start:
            q = q.where(StudentProgress.assessed_on >= period.start)
        for p in scope.db.scalars(q.order_by(StudentProgress.assessed_on)):
            rows.append({"child": child.full_name, "activity": act, "date": str(p.assessed_on),
                         "level": p.level.name if p.level else None, "score": p.score,
                         "skills_achieved": p.skills_achieved, "skills_pending": p.skills_pending,
                         "comment": p.coach_comment,
                         "next_assessment": str(p.next_assessment_on) if p.next_assessment_on else None})
    return {"period": period.label, "rows": rows}


# ----------------------------------------------------------------- coach scope
def _coach_enrollments(db: Session, coach: CoachProfile):
    return db.execute(
        select(Enrollment, Child, Batch, Activity.name).join(Child, Child.id == Enrollment.child_id)
        .join(Batch, Batch.id == Enrollment.batch_id).join(Activity, Activity.id == Batch.activity_id)
        .where(Batch.coach_id == coach.id, Enrollment.status.in_([EnrollmentStatus.ACTIVE, EnrollmentStatus.TRIAL]))
        .order_by(Batch.name, Child.full_name)).all()


def coach_unpaid(db: Session, coach: CoachProfile, period: Period | None, today: date) -> dict:
    q = select(Invoice).where(Invoice.coach_id == coach.id, Invoice.status == InvoiceStatus.ISSUED)
    if period and period.start:
        q = q.where(Invoice.period_start <= period.end, Invoice.period_end >= period.start)
    rows = []
    for inv in db.scalars(q.order_by(Invoice.due_date)):
        o = invoice_out(db, inv, today)
        if o.balance <= 0:
            continue
        parents = db.scalars(select(User.full_name).join(ParentChild, ParentChild.parent_id == User.id)
                             .where(ParentChild.child_id == inv.child_id)).all()
        rows.append({"child": o.child_name, "parents": list(parents), "invoice": o.number,
                     "description": o.description, "balance": _f(o.balance), "due_date": str(o.due_date),
                     "overdue": o.is_overdue, "awaiting_your_confirmation": _f(o.pending_verification)})
    return {"period": period.label if period else "all", "rows": rows,
            "total_outstanding": round(sum(r["balance"] for r in rows), 2)}


def coach_attendance(db: Session, coach: CoachProfile, period: Period) -> dict:
    sessions = db.scalars(select(ClassSession).join(Batch).where(
        Batch.coach_id == coach.id, ClassSession.session_date.between(period.start, period.end))).all()
    conducted = [s for s in sessions if s.status == SessionStatus.CONDUCTED]
    att = db.scalars(select(Attendance).where(Attendance.session_id.in_([s.id for s in conducted]))).all()
    present = sum(1 for a in att if a.status == AttendanceStatus.PRESENT)
    students = {a.enrollment_id for a in att if a.status == AttendanceStatus.PRESENT}
    return {"period": period.label, "sessions_conducted": len(conducted),
            "sessions_cancelled": sum(1 for s in sessions if s.status == SessionStatus.CANCELLED),
            "sessions_unmarked": sum(1 for s in sessions if s.status == SessionStatus.SCHEDULED
                                     and s.session_date < date.today()),
            "attendance_marks": len(att), "present_marks": present, "unique_students_present": len(students),
            "attendance_pct": round(100 * present / len(att), 1) if att else None}


def coach_absence_streaks(db: Session, coach: CoachProfile, min_streak: int = 3) -> dict:
    rows = []
    for enr, child, batch, act in _coach_enrollments(db, coach):
        n = consecutive_absences(db, enr)
        if n >= min_streak:
            rows.append({"child": child.full_name, "batch": batch.name, "activity": act, "consecutive_missed": n})
    return {"min_streak": min_streak, "rows": rows}


def coach_revenue(db: Session, coach: CoachProfile, period: Period) -> dict:
    q = select(Payment).where(Payment.coach_id == coach.id, Payment.status == PaymentStatus.VERIFIED)
    if period.start:
        q = q.where(Payment.paid_on.between(period.start, period.end))
    pays = db.scalars(q).all()
    pending = db.scalars(select(Payment).where(Payment.coach_id == coach.id,
                                               Payment.status == PaymentStatus.REPORTED)).all()
    by_method: dict[str, int] = {}
    for p in pays:
        by_method[p.method] = by_method.get(p.method, 0) + p.amount_paise
    return {"period": period.label, "received": _f(to_rupees(sum(p.amount_paise for p in pays))),
            "payments": len(pays), "by_method": {k: _f(to_rupees(v)) for k, v in by_method.items()},
            "awaiting_confirmation": _f(to_rupees(sum(p.amount_paise for p in pending))),
            "awaiting_confirmation_count": len(pending)}


def coach_attendance_sheet(db: Session, coach: CoachProfile, day: date) -> dict:
    sheets = []
    for s in db.scalars(select(ClassSession).join(Batch).where(
            Batch.coach_id == coach.id, ClassSession.session_date == day,
            ClassSession.status != SessionStatus.CANCELLED).order_by(ClassSession.start_time)):
        students = db.execute(select(Enrollment.id, Child.full_name).join(Child).where(
            Enrollment.batch_id == s.batch_id, Enrollment.status.in_([EnrollmentStatus.ACTIVE, EnrollmentStatus.TRIAL]))
            .order_by(Child.full_name)).all()
        sheets.append({"session_id": s.id, "batch": s.batch.name, "date": str(day),
                       "start_time": s.start_time.strftime("%H:%M") if s.start_time else None,
                       "students": [{"enrollment_id": e, "name": n} for e, n in students]})
    return {"date": str(day), "sessions": sheets}


def coach_reminder_draft(db: Session, coach: CoachProfile, today: date) -> dict:
    unpaid = coach_unpaid(db, coach, None, today)
    drafts = []
    for r in unpaid["rows"]:
        if r["awaiting_your_confirmation"] >= r["balance"]:
            continue  # parent already reported it; confirm instead of nagging
        greeting = f"Hi {r['parents'][0].split()[0]}" if r["parents"] else "Hello"
        due = date.fromisoformat(r["due_date"])
        drafts.append({"child": r["child"], "to": r["parents"], "message": (
            f"{greeting}, a gentle reminder that ₹{r['balance']:,.0f} for {r['child']}'s "
            f"{r['description']} {'was' if r['overdue'] else 'is'} due on {due:%d %b}. "
            f"You can pay by UPI and upload the screenshot in the app. Thank you! – {coach.display_name}")})
    return {"drafts": drafts, "note": "Drafts only. Nothing has been sent."}


def tomorrow(today: date) -> date:
    return today + timedelta(days=1)
