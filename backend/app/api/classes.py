from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException
from sqlalchemy import or_, select

from app.core.permissions import (
    DB, CurrentCoach, CurrentUser, child_ids_for_parent, get_owned_batch, is_guardian, not_found,
)
from app.models import (
    Attendance, AttendanceCorrection, Batch, Child, ClassSession, CoachProfile, Enrollment,
)
from app.models.enums import (
    AttendanceStatus, CorrectionStatus, EnrollmentStatus, NotificationType, SessionStatus,
)
from app.schemas.activities import (
    AttendanceIn, AttendanceMark, AttendanceOut, CorrectionIn, CorrectionOut, CorrectionResolveIn, GenerateSessionsIn, SessionIn,
    SessionOut, SessionUpdate,
)
from app.services.attendance import enrollment_stats
from app.services.common import audit, guardian_ids, notify
from app.services.messaging import flush
from app.services.reminders import cancellation_messages

router = APIRouter(tags=["classes & attendance"])

ACTIVE = (EnrollmentStatus.ACTIVE, EnrollmentStatus.TRIAL)


def _owned_session(db, coach: CoachProfile, session_id: str) -> ClassSession:
    s = db.get(ClassSession, session_id)
    if not s or db.get(Batch, s.batch_id).coach_id != coach.id:
        raise not_found("Class")
    return s


def _batch_guardians(db, batch_id: str) -> set[str]:
    ids: set[str] = set()
    for child_id in db.scalars(select(Enrollment.child_id).where(Enrollment.batch_id == batch_id,
                                                                 Enrollment.status.in_(ACTIVE))):
        ids.update(guardian_ids(db, child_id))
    return ids


@router.post("/classes", response_model=SessionOut, status_code=201)
def create_session(body: SessionIn, db: DB, coach: CurrentCoach):
    batch = get_owned_batch(db, coach, body.batch_id)
    if body.makeup_for_id:
        orig = _owned_session(db, coach, body.makeup_for_id)
        if orig.status != SessionStatus.CANCELLED:
            raise HTTPException(422, "Make-up classes replace a cancelled class")
    s = ClassSession(batch_id=batch.id, session_date=body.session_date,
                     start_time=body.start_time or batch.start_time, end_time=body.end_time or batch.end_time,
                     topic=body.topic, is_makeup=body.is_makeup or bool(body.makeup_for_id),
                     makeup_for_id=body.makeup_for_id)
    db.add(s)
    if s.is_makeup:
        notify(db, _batch_guardians(db, batch.id), NotificationType.ANNOUNCEMENT, "Make-up class scheduled",
               f"{batch.name} on {body.session_date:%a %d %b}", {"batch_id": batch.id})
    db.commit()
    return s


@router.post("/classes/generate", response_model=list[SessionOut], status_code=201)
def generate_sessions(body: GenerateSessionsIn, db: DB, coach: CurrentCoach):
    """Create sessions from the batch's weekly schedule. Skips dates that already have one."""
    batch = get_owned_batch(db, coach, body.batch_id)
    if not batch.days_of_week:
        raise HTTPException(422, "Batch has no days_of_week")
    if (body.to_date - body.from_date).days > 120:
        raise HTTPException(422, "Generate at most 120 days at a time")
    existing = set(db.scalars(select(ClassSession.session_date).where(
        ClassSession.batch_id == batch.id, ClassSession.session_date.between(body.from_date, body.to_date),
        ClassSession.is_makeup.is_(False))))
    created, d = [], body.from_date
    while d <= body.to_date:
        if d.weekday() in batch.days_of_week and d not in existing:
            s = ClassSession(batch_id=batch.id, session_date=d, start_time=batch.start_time, end_time=batch.end_time)
            db.add(s)
            created.append(s)
        d += timedelta(days=1)
    db.commit()
    return created


@router.get("/classes", response_model=list[SessionOut])
def list_sessions(db: DB, user: CurrentUser, from_date: date | None = None, to_date: date | None = None,
                  batch_id: str | None = None):
    coach_id = db.scalar(select(CoachProfile.id).where(CoachProfile.user_id == user.id))
    child_ids = child_ids_for_parent(db, user)
    visible = []
    if coach_id:
        visible.append(Batch.coach_id == coach_id)
    if child_ids:
        visible.append(Batch.id.in_(select(Enrollment.batch_id).where(Enrollment.child_id.in_(child_ids))))
    if not visible:
        return []
    q = select(ClassSession).join(Batch).where(or_(*visible))
    if batch_id:
        q = q.where(ClassSession.batch_id == batch_id)
    q = q.where(ClassSession.session_date >= (from_date or date.today() - timedelta(days=30)))
    if to_date:
        q = q.where(ClassSession.session_date <= to_date)
    return db.scalars(q.order_by(ClassSession.session_date, ClassSession.start_time).limit(500)).all()


@router.patch("/classes/{session_id}", response_model=SessionOut)
def update_session(session_id: str, body: SessionUpdate, db: DB, user: CurrentUser, coach: CurrentCoach):
    s = _owned_session(db, coach, session_id)
    before = {"date": str(s.session_date), "status": s.status}
    batch = db.get(Batch, s.batch_id)
    if body.cancel:
        if s.status == SessionStatus.CONDUCTED:
            raise HTTPException(409, "Attendance is already recorded; correct it instead of cancelling")
        s.status = SessionStatus.CANCELLED
        s.cancellation_reason = body.cancellation_reason
        notify(db, _batch_guardians(db, s.batch_id), NotificationType.CLASS_CANCELLED,
               f"{batch.name}: class on {s.session_date:%a %d %b} cancelled",
               body.cancellation_reason or "Cancelled by coach. It will not be deducted from your package.",
               {"session_id": s.id})
        cancellation_messages(db, s, batch)
    rescheduled = body.session_date and body.session_date != s.session_date
    for field in ("session_date", "start_time", "end_time", "topic", "notes"):
        if (v := getattr(body, field)) is not None:
            setattr(s, field, v)
    if rescheduled and not body.cancel:
        notify(db, _batch_guardians(db, s.batch_id), NotificationType.ANNOUNCEMENT,
               f"{batch.name}: class moved to {s.session_date:%a %d %b}", None, {"session_id": s.id})
    audit(db, user.id, "class_session", s.id, "update", before=before,
          after={"date": str(s.session_date), "status": s.status})
    db.commit()
    if body.cancel:
        flush(db)
    return s


@router.post("/classes/{session_id}/attendance", response_model=list[AttendanceOut])
def mark_attendance(session_id: str, body: AttendanceIn, db: DB, user: CurrentUser, coach: CurrentCoach):
    """Batch-wise marking. Re-posting updates records (and is audited)."""
    s = _owned_session(db, coach, session_id)
    if not body.records and not body.default_status:
        raise HTTPException(422, "Send records and/or default_status")
    if s.status == SessionStatus.CANCELLED:
        raise HTTPException(409, "Class was cancelled")
    if s.session_date > date.today():
        raise HTTPException(422, "Cannot mark attendance for a future class")
    enrolled = {e.id: e for e in db.scalars(select(Enrollment).where(
        Enrollment.batch_id == s.batch_id, Enrollment.start_date <= s.session_date))}
    marks = {r.enrollment_id: r for r in body.records}
    unknown = set(marks) - set(enrolled)
    if unknown:
        raise HTTPException(422, f"Not enrolled in this batch: {sorted(unknown)}")
    if body.default_status:
        for eid, e in enrolled.items():
            if eid not in marks and e.status in ACTIVE:
                marks[eid] = AttendanceMark(enrollment_id=eid, status=body.default_status)

    now = datetime.now(timezone.utc)
    existing = {a.enrollment_id: a for a in s.attendance}
    out = []
    for eid, m in marks.items():
        a = existing.get(eid)
        if a:
            if a.status != m.status:
                audit(db, user.id, "attendance", a.id, "update", before={"status": a.status},
                      after={"status": m.status})
            a.status, a.remark, a.marked_by, a.marked_at = m.status, m.remark, user.id, now
        else:
            a = Attendance(session_id=s.id, enrollment_id=eid, status=m.status, remark=m.remark,
                           marked_by=user.id, marked_at=now)
            db.add(a)
        out.append(a)
        enr = enrolled[eid]
        child = db.get(Child, enr.child_id)
        notify(db, guardian_ids(db, enr.child_id), NotificationType.ATTENDANCE_MARKED,
               f"{child.full_name.split()[0]} marked {m.status}", f"{s.batch.name}, {s.session_date:%d %b}",
               {"session_id": s.id, "enrollment_id": eid})
    s.status = SessionStatus.CONDUCTED
    db.flush()
    # Low-balance nudges for prepaid packages.
    for eid in marks:
        st = enrollment_stats(db, enrolled[eid])
        if st.remaining_basis == "package" and st.remaining is not None and st.remaining <= 2:
            notify(db, guardian_ids(db, enrolled[eid].child_id), NotificationType.LOW_BALANCE,
                   f"Only {st.remaining} class(es) left in the package", s.batch.name, {"enrollment_id": eid})
    db.commit()
    return out


@router.get("/classes/{session_id}/attendance", response_model=list[AttendanceOut])
def session_attendance(session_id: str, db: DB, coach: CurrentCoach):
    return _owned_session(db, coach, session_id).attendance


# ---------------------------------------------------------------- corrections
@router.post("/attendance/{attendance_id}/corrections", response_model=CorrectionOut, status_code=201)
def request_correction(attendance_id: str, body: CorrectionIn, db: DB, user: CurrentUser):
    a = db.get(Attendance, attendance_id)
    if not a or not is_guardian(db, user, a.enrollment.child_id):
        raise not_found("Attendance record")
    if a.status == body.requested_status:
        raise HTTPException(422, "Record already has that status")
    c = AttendanceCorrection(attendance_id=a.id, requested_by=user.id, requested_status=body.requested_status,
                             reason=body.reason)
    db.add(c)
    coach = db.get(CoachProfile, a.session.batch.coach_id)
    notify(db, [coach.user_id], NotificationType.CORRECTION_REQUEST, "Attendance correction requested",
           body.reason, {"attendance_id": a.id})
    db.commit()
    return c


@router.get("/attendance/corrections", response_model=list[CorrectionOut])
def list_corrections(db: DB, coach: CurrentCoach, status: CorrectionStatus = CorrectionStatus.OPEN):
    return db.scalars(select(AttendanceCorrection).join(Attendance).join(ClassSession).join(Batch).where(
        Batch.coach_id == coach.id, AttendanceCorrection.status == status)).all()


@router.post("/attendance/corrections/{correction_id}/resolve", response_model=CorrectionOut)
def resolve_correction(correction_id: str, body: CorrectionResolveIn, db: DB, user: CurrentUser,
                       coach: CurrentCoach):
    c = db.get(AttendanceCorrection, correction_id)
    if not c:
        raise not_found("Correction")
    a = db.get(Attendance, c.attendance_id)
    if a.session.batch.coach_id != coach.id:
        raise not_found("Correction")
    if c.status != CorrectionStatus.OPEN:
        raise HTTPException(409, "Already resolved")
    c.status = CorrectionStatus.ACCEPTED if body.accept else CorrectionStatus.REJECTED
    c.resolved_by, c.resolution_note = user.id, body.note
    if body.accept:
        audit(db, user.id, "attendance", a.id, "correction", before={"status": a.status},
              after={"status": c.requested_status}, note=f"correction {c.id}")
        a.status = AttendanceStatus(c.requested_status)
    notify(db, [c.requested_by], NotificationType.CORRECTION_RESOLVED,
           f"Attendance correction {c.status}", body.note, {"attendance_id": a.id})
    db.commit()
    return c
