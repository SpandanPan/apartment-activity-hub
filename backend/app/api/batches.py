from datetime import date

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, or_, select

from app.core.permissions import DB, CurrentCoach, CurrentUser, child_ids_for_parent, get_owned_batch, not_found
from app.models import Activity, Batch, Child, CoachCommunity, CoachProfile, Enrollment, FeePlan, ParentChild, User
from app.models.enums import CoachApproval, EnrollmentStatus
from app.schemas.activities import BatchIn, BatchOut, EnrollmentIn, EnrollmentOut
from app.services.common import audit

router = APIRouter(prefix="/batches", tags=["batches"])

ACTIVE = (EnrollmentStatus.ACTIVE, EnrollmentStatus.TRIAL)


def _out(db, b: Batch) -> BatchOut:
    n = db.scalar(select(func.count(Enrollment.id)).where(Enrollment.batch_id == b.id,
                                                          Enrollment.status.in_(ACTIVE))) or 0
    return BatchOut.model_validate(b).model_copy(update={"enrolled_count": n})


@router.post("", response_model=BatchOut, status_code=201)
def create_batch(body: BatchIn, db: DB, coach: CurrentCoach):
    link = db.scalar(select(CoachCommunity).where(CoachCommunity.coach_id == coach.id,
                                                  CoachCommunity.community_id == body.community_id))
    if not link or link.approval_status != CoachApproval.APPROVED:
        raise HTTPException(403, "You are not approved to run classes in this community")
    if not db.get(Activity, body.activity_id):
        raise not_found("Activity")
    if body.default_fee_plan_id:
        plan = db.get(FeePlan, body.default_fee_plan_id)
        if not plan or plan.coach_id != coach.id:
            raise not_found("Fee plan")
    if any(d not in range(7) for d in body.days_of_week):
        raise HTTPException(422, "days_of_week must be 0 (Mon) to 6 (Sun)")
    b = Batch(coach_id=coach.id, **body.model_dump())
    db.add(b)
    db.commit()
    return _out(db, b)


@router.get("", response_model=list[BatchOut])
def list_batches(db: DB, user: CurrentUser):
    """Coaches see their batches; parents see batches their children are in."""
    coach_id = db.scalar(select(CoachProfile.id).where(CoachProfile.user_id == user.id))
    q = select(Batch)
    child_ids = child_ids_for_parent(db, user)
    conds = []
    if coach_id:
        conds.append(Batch.coach_id == coach_id)
    if child_ids:
        conds.append(Batch.id.in_(select(Enrollment.batch_id).where(Enrollment.child_id.in_(child_ids))))
    if not conds:
        return []
    return [_out(db, b) for b in db.scalars(q.where(or_(*conds)).order_by(Batch.name))]


@router.get("/{batch_id}/students")
def batch_students(batch_id: str, db: DB, coach: CurrentCoach):
    batch = get_owned_batch(db, coach, batch_id)
    rows = db.execute(select(Enrollment, Child).join(Child).where(Enrollment.batch_id == batch.id)
                      .order_by(Child.full_name)).all()
    out = []
    for e, c in rows:
        parents = db.execute(select(User.full_name, User.phone).join(ParentChild, ParentChild.parent_id == User.id)
                             .where(ParentChild.child_id == c.id)).all()
        out.append({"enrollment_id": e.id, "child_id": c.id, "name": c.full_name, "status": e.status,
                    "start_date": e.start_date, "fee_plan_id": e.fee_plan_id, "notes": c.notes,
                    "parents": [{"name": n, "phone": p} for n, p in parents]})
    return out


@router.post("/{batch_id}/enrollments", response_model=EnrollmentOut, status_code=201)
def enroll(batch_id: str, body: EnrollmentIn, db: DB, user: CurrentUser, coach: CurrentCoach):
    batch = get_owned_batch(db, coach, batch_id)
    if not db.get(Child, body.child_id):
        raise not_found("Child")
    if db.scalar(select(Enrollment).where(Enrollment.batch_id == batch.id, Enrollment.child_id == body.child_id)):
        raise HTTPException(409, "Child is already enrolled in this batch")
    if batch.capacity:
        n = db.scalar(select(func.count(Enrollment.id)).where(Enrollment.batch_id == batch.id,
                                                              Enrollment.status.in_(ACTIVE)))
        if n >= batch.capacity:
            raise HTTPException(409, "Batch is full")
    plan_id = body.fee_plan_id or batch.default_fee_plan_id
    if plan_id:
        plan = db.get(FeePlan, plan_id)
        if not plan or plan.coach_id != coach.id:
            raise not_found("Fee plan")
    e = Enrollment(child_id=body.child_id, batch_id=batch.id, fee_plan_id=plan_id, status=body.status,
                   start_date=body.start_date or date.today())
    db.add(e)
    db.flush()
    audit(db, user.id, "enrollment", e.id, "create", after={"child": body.child_id, "batch": batch.id})
    db.commit()
    return e


@router.patch("/{batch_id}/enrollments/{enrollment_id}", response_model=EnrollmentOut)
def update_enrollment(batch_id: str, enrollment_id: str, status: EnrollmentStatus, db: DB, user: CurrentUser,
                      coach: CurrentCoach):
    get_owned_batch(db, coach, batch_id)
    e = db.get(Enrollment, enrollment_id)
    if not e or e.batch_id != batch_id:
        raise not_found("Enrollment")
    before = e.status
    e.status = status
    if status == EnrollmentStatus.ENDED and not e.end_date:
        e.end_date = date.today()
    audit(db, user.id, "enrollment", e.id, "status", before={"status": before}, after={"status": status})
    db.commit()
    return e
