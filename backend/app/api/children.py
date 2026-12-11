from datetime import date

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.ai.report_generator import monthly_report
from app.core.permissions import (
    DB, CurrentUser, assert_can_view_child, assert_guardian, child_ids_for_parent, not_found,
)
from app.models import (
    Activity, Announcement, Attendance, Batch, Child, ClassSession, CoachProfile, Enrollment, Invoice, ParentChild,
    StudentProgress, User,
)
from app.models.enums import EnrollmentStatus, InvoiceStatus, SessionStatus
from app.schemas.activities import ProgressOut
from app.schemas.billing import InvoiceOut
from app.schemas.people import ChildIn, ChildOut, ChildUpdate, GuardianIn
from app.services.attendance import enrollment_stats
from app.services.billing import invoice_out
from app.services.common import audit

router = APIRouter(prefix="/children", tags=["children & family"])
ACTIVE = (EnrollmentStatus.ACTIVE, EnrollmentStatus.TRIAL)


@router.post("", response_model=ChildOut, status_code=201)
def add_child(body: ChildIn, db: DB, user: CurrentUser):
    data = body.model_dump(exclude={"relationship_label"})
    child = Child(**data)
    child.guardians.append(ParentChild(parent_id=user.id, relationship_label=body.relationship_label))
    db.add(child)
    db.flush()
    audit(db, user.id, "child", child.id, "create")
    db.commit()
    return child


@router.get("", response_model=list[ChildOut])
def my_children(db: DB, user: CurrentUser):
    ids = child_ids_for_parent(db, user)
    return db.scalars(select(Child).where(Child.id.in_(ids)).order_by(Child.full_name)).all() if ids else []


@router.get("/{child_id}", response_model=ChildOut)
def get_child(child_id: str, db: DB, user: CurrentUser):
    assert_can_view_child(db, user, child_id)
    return db.get(Child, child_id)


@router.patch("/{child_id}", response_model=ChildOut)
def update_child(child_id: str, body: ChildUpdate, db: DB, user: CurrentUser):
    assert_guardian(db, user, child_id)
    child = db.get(Child, child_id)
    changes = body.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(child, k, v)
    audit(db, user.id, "child", child.id, "update", after={k: str(v) for k, v in changes.items()})
    db.commit()
    return child


@router.post("/{child_id}/guardians", status_code=201)
def add_guardian(child_id: str, body: GuardianIn, db: DB, user: CurrentUser):
    """Link a second parent/guardian who already has an account."""
    assert_guardian(db, user, child_id)
    other = db.scalar(select(User).where(User.email == body.email.lower()))
    if not other:
        raise not_found("User with that email")
    if db.scalar(select(ParentChild).where(ParentChild.child_id == child_id, ParentChild.parent_id == other.id)):
        raise HTTPException(409, "Already a guardian")
    db.add(ParentChild(parent_id=other.id, child_id=child_id, relationship_label=body.relationship_label,
                       is_primary=False))
    audit(db, user.id, "child", child_id, "add_guardian", after={"guardian": other.id})
    db.commit()
    return {"detail": "Guardian added"}


def _child_enrollments(db, child_id: str):
    return db.execute(select(Enrollment, Batch, Activity.name, CoachProfile.display_name)
                      .join(Batch, Batch.id == Enrollment.batch_id).join(Activity, Activity.id == Batch.activity_id)
                      .join(CoachProfile, CoachProfile.id == Batch.coach_id)
                      .where(Enrollment.child_id == child_id)).all()


@router.get("/{child_id}/dashboard")
def child_dashboard(child_id: str, db: DB, user: CurrentUser):
    assert_can_view_child(db, user, child_id)
    today = date.today()
    month_start = today.replace(day=1)
    activities = []
    for enr, batch, act, coach in _child_enrollments(db, child_id):
        s_all = enrollment_stats(db, enr, today=today)
        s_month = enrollment_stats(db, enr, month_start, today, today)
        nxt = db.scalars(select(ClassSession).where(
            ClassSession.batch_id == batch.id, ClassSession.status == SessionStatus.SCHEDULED,
            ClassSession.session_date >= today).order_by(ClassSession.session_date)).first()
        latest = db.scalars(select(StudentProgress).where(StudentProgress.enrollment_id == enr.id)
                            .order_by(StudentProgress.assessed_on.desc())).first()
        activities.append({
            "enrollment_id": enr.id, "activity": act, "coach": coach, "batch": batch.name, "status": enr.status,
            "days_of_week": batch.days_of_week,
            "start_time": batch.start_time.strftime("%H:%M") if batch.start_time else None,
            "this_month": {"conducted": s_month.conducted, "attended": s_month.present,
                           "missed": s_month.absent + s_month.excused, "cancelled": s_month.cancelled},
            "lifetime_attendance_pct": s_all.attendance_pct,
            "remaining": s_all.remaining, "remaining_basis": s_all.remaining_basis,
            "credits_purchased": s_all.credits_purchased, "credits_used": s_all.credits_used,
            "next_class": str(nxt.session_date) if nxt else None,
            "current_level": latest.level.name if latest and latest.level else None,
        })
    return {"child": ChildOut.model_validate(db.get(Child, child_id)), "activities": activities}


@router.get("/{child_id}/attendance")
def child_attendance(child_id: str, db: DB, user: CurrentUser, from_date: date | None = None,
                     to_date: date | None = None):
    """Monthly-calendar friendly list: every session in the child's batches with their status."""
    assert_can_view_child(db, user, child_id)
    rows = []
    for enr, batch, act, _ in _child_enrollments(db, child_id):
        q = select(ClassSession).where(ClassSession.batch_id == batch.id,
                                       ClassSession.session_date >= max(enr.start_date, from_date or enr.start_date))
        if to_date:
            q = q.where(ClassSession.session_date <= to_date)
        recs = {a.session_id: a for a in db.scalars(select(Attendance).where(Attendance.enrollment_id == enr.id))}
        for s in db.scalars(q.order_by(ClassSession.session_date)):
            a = recs.get(s.id)
            rows.append({"date": str(s.session_date), "activity": act, "session_id": s.id,
                         "session_status": s.status, "cancellation_reason": s.cancellation_reason,
                         "is_makeup": s.is_makeup, "attendance": a.status if a else None,
                         "attendance_id": a.id if a else None})
        stats = enrollment_stats(db, enr, from_date, to_date)
        rows.append({"summary": True, "activity": act, **stats.as_dict()})
    return rows


@router.get("/{child_id}/invoices", response_model=list[InvoiceOut])
def child_invoices(child_id: str, db: DB, user: CurrentUser):
    assert_can_view_child(db, user, child_id)
    return [invoice_out(db, i) for i in db.scalars(select(Invoice).where(Invoice.child_id == child_id)
                                                   .order_by(Invoice.due_date.desc()))]


@router.get("/{child_id}/progress", response_model=list[ProgressOut])
def child_progress(child_id: str, db: DB, user: CurrentUser):
    assert_can_view_child(db, user, child_id)
    out = []
    for enr, _, act, _ in _child_enrollments(db, child_id):
        for p in db.scalars(select(StudentProgress).where(StudentProgress.enrollment_id == enr.id)
                            .order_by(StudentProgress.assessed_on)):
            out.append(ProgressOut.model_validate(p).model_copy(
                update={"level_name": p.level.name if p.level else None, "activity": act}))
    return out


@router.get("/{child_id}/reports/monthly")
def child_monthly_report(child_id: str, year: int, month: int, db: DB, user: CurrentUser):
    assert_can_view_child(db, user, child_id)
    if not 1 <= month <= 12:
        raise HTTPException(422, "month must be 1-12")
    return monthly_report(db, db.get(Child, child_id), year, month)


# ------------------------------------------------------------- family dashboard
family = APIRouter(prefix="/family", tags=["children & family"])


@family.get("/dashboard")
def family_dashboard(db: DB, user: CurrentUser):
    """Everything a parent needs on one screen."""
    today = date.today()
    month_start = today.replace(day=1)
    child_ids = child_ids_for_parent(db, user)
    children, totals = [], {"attended_this_month": 0, "remaining": 0, "upcoming_7_days": 0}
    batch_ids: set[str] = set()
    upcoming = []
    for cid in child_ids:
        child = db.get(Child, cid)
        acts = []
        for enr, batch, act, coach in _child_enrollments(db, cid):
            if enr.status not in ACTIVE:
                continue
            batch_ids.add(batch.id)
            s = enrollment_stats(db, enr, today=today)
            m = enrollment_stats(db, enr, month_start, today, today)
            totals["attended_this_month"] += m.present
            totals["remaining"] += s.remaining or 0
            for sess in db.scalars(select(ClassSession).where(
                    ClassSession.batch_id == batch.id, ClassSession.status == SessionStatus.SCHEDULED,
                    ClassSession.session_date.between(today, date.fromordinal(today.toordinal() + 7)))
                    .order_by(ClassSession.session_date)):
                totals["upcoming_7_days"] += 1
                upcoming.append({"child": child.full_name, "activity": act, "date": str(sess.session_date),
                                 "start_time": sess.start_time.strftime("%H:%M") if sess.start_time else None})
            acts.append({"activity": act, "coach": coach, "days_of_week": batch.days_of_week,
                         "completed": s.credits_used if s.remaining_basis == "package" else m.present,
                         "of": s.credits_purchased if s.remaining_basis == "package" else m.conducted,
                         "remaining": s.remaining, "remaining_basis": s.remaining_basis,
                         "attended_this_month": m.present, "missed_this_month": m.absent + m.excused})
        children.append({"id": cid, "name": child.full_name, "activities": acts})

    invoices = [invoice_out(db, i, today) for i in db.scalars(select(Invoice).where(
        Invoice.child_id.in_(child_ids), Invoice.status == InvoiceStatus.ISSUED))] if child_ids else []
    pending = sorted([i for i in invoices if i.balance > 0], key=lambda i: i.due_date)
    announcements = db.scalars(select(Announcement).where(
        (Announcement.batch_id.in_(batch_ids)) |
        (Announcement.batch_id.is_(None) & Announcement.coach_id.in_(
            select(Batch.coach_id).where(Batch.id.in_(batch_ids)))))
        .order_by(Announcement.created_at.desc()).limit(5)).all() if batch_ids else []
    upcoming.sort(key=lambda r: (r["date"], r["start_time"] or ""))
    return {
        "greeting_name": user.full_name.split()[0],
        "totals": {**totals, "pending_amount": sum((i.balance for i in pending), start=0)},
        "children": children,
        "upcoming_classes": upcoming[:10],
        "pending_payments": pending,
        "next_due": pending[0] if pending else None,
        "announcements": [{"id": a.id, "title": a.title, "body": a.body, "created_at": a.created_at}
                          for a in announcements],
    }
