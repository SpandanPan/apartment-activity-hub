from datetime import date

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, or_, select

from app.core.permissions import (
    DB, CurrentCoach, CurrentUser, child_ids_for_parent, get_owned_batch, is_guardian, not_found,
)
from app.core.security import INVITED
from app.models import (
    Activity, Batch, Child, CoachCommunity, CoachProfile, Community, CommunityMember, Enrollment, FeePlan, ParentChild,
    User, UserRole,
)
from app.models.enums import CoachApproval, EnrollmentStatus, NotificationType, Role
from app.schemas.activities import (
    AddStudentIn, AddStudentOut, BatchIn, BatchOut, DiscoverOut, EnrollmentIn, EnrollmentOut, JoinIn,
)
from app.schemas.common import to_rupees
from app.services.common import audit, guardian_ids, notify
from app.services.reviews import rating_summary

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
    if body.activity_id:
        if not db.get(Activity, body.activity_id):
            raise not_found("Activity")
    elif body.activity_name and body.activity_name.strip():
        name = body.activity_name.strip().title()
        act = db.scalar(select(Activity).where(Activity.name.ilike(name)))
        if not act:
            act = Activity(name=name)
            db.add(act)
            db.flush()
        body.activity_id = act.id
    else:
        raise HTTPException(422, "Give activity_id or activity_name")
    if body.default_fee_plan_id:
        plan = db.get(FeePlan, body.default_fee_plan_id)
        if not plan or plan.coach_id != coach.id:
            raise not_found("Fee plan")
    if any(d not in range(7) for d in body.days_of_week):
        raise HTTPException(422, "days_of_week must be 0 (Mon) to 6 (Sun)")
    b = Batch(coach_id=coach.id, **body.model_dump(exclude={"activity_name"}))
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


@router.post("/{batch_id}/invite")
def batch_invite(batch_id: str, db: DB, coach: CurrentCoach):
    """Shareable join link for the coach's WhatsApp group."""
    import secrets  # noqa: PLC0415

    batch = get_owned_batch(db, coach, batch_id)
    if not batch.invite_code:
        batch.invite_code = secrets.token_urlsafe(6).replace("-", "x").replace("_", "y")[:8]
        db.commit()
    return {"code": batch.invite_code, "path": f"/#/join/{batch.invite_code}"}


@router.get("/discover", response_model=list[DiscoverOut])
def discover(db: DB, user: CurrentUser, community_id: str | None = None):
    """Classes a parent can join: active batches in their societies (or the one asked for)."""
    my_comms = list(db.scalars(select(CommunityMember.community_id).where(CommunityMember.user_id == user.id)))
    comms = [community_id] if community_id else my_comms
    if community_id and community_id not in my_comms:
        raise HTTPException(403, "Join this society first")
    kids = {c.id: c.full_name for c in db.scalars(select(Child).join(ParentChild).where(ParentChild.parent_id == user.id))}
    out = []
    rows = db.execute(select(Batch, Activity, CoachProfile, Community).join(Activity, Activity.id == Batch.activity_id)
                      .join(CoachProfile, CoachProfile.id == Batch.coach_id).join(Community, Community.id == Batch.community_id)
                      .where(Batch.community_id.in_(comms), Batch.is_active.is_(True)).order_by(Activity.name, Batch.name)).all()
    for b, act, coach, comm in rows:
        plan = db.get(FeePlan, b.default_fee_plan_id) if b.default_fee_plan_id else None
        enrolled = db.execute(select(Enrollment.child_id, Enrollment.status).where(
            Enrollment.batch_id == b.id, Enrollment.status.in_(ACTIVE))).all()
        mine = [{"child_id": cid, "name": kids[cid], "status": st} for cid, st in enrolled if cid in kids]
        out.append(DiscoverOut(
            id=b.id, name=b.name, activity=act.name, category=act.category, coach=coach.display_name, coach_id=coach.id,
            coach_phone=db.get(User, coach.user_id).phone,
            coach_rating=rating_summary(db, coach.id)["rating"], coach_rating_count=rating_summary(db, coach.id)["rating_count"],
            community=comm.name, level=b.level, min_age=b.min_age, max_age=b.max_age, days_of_week=b.days_of_week,
            start_time=b.start_time, end_time=b.end_time, venue=b.venue,
            fee=to_rupees(plan.amount_paise) if plan else None, fee_type=plan.plan_type if plan else None,
            classes_included=plan.classes_included if plan else None,
            seats_left=max(b.capacity - len(enrolled), 0) if b.capacity else None, enrolled_children=mine))
    return out


@router.post("/{batch_id}/join", response_model=EnrollmentOut, status_code=201)
def join_batch(batch_id: str, body: JoinIn, db: DB, user: CurrentUser):
    """Parent books a trial for their child. The coach approves it to make it active."""
    batch = db.get(Batch, batch_id)
    if not batch or not batch.is_active:
        raise not_found("Class")
    if not is_guardian(db, user, body.child_id):
        raise not_found("Child")
    if not db.scalar(select(CommunityMember.id).where(CommunityMember.user_id == user.id,
                                                      CommunityMember.community_id == batch.community_id)):
        raise HTTPException(403, "Join this society first")
    existing = db.scalar(select(Enrollment).where(Enrollment.batch_id == batch.id, Enrollment.child_id == body.child_id))
    if existing and existing.status in ACTIVE:
        raise HTTPException(409, "Already enrolled in this class")
    if batch.capacity:
        n = db.scalar(select(func.count(Enrollment.id)).where(Enrollment.batch_id == batch.id,
                                                              Enrollment.status.in_(ACTIVE)))
        if n >= batch.capacity:
            raise HTTPException(409, "This class is full")
    if existing:
        existing.status, existing.end_date = EnrollmentStatus.TRIAL, None
        e = existing
    else:
        e = Enrollment(child_id=body.child_id, batch_id=batch.id, fee_plan_id=batch.default_fee_plan_id,
                       status=EnrollmentStatus.TRIAL, start_date=date.today())
        db.add(e)
    db.flush()
    child = db.get(Child, body.child_id)
    coach = db.get(CoachProfile, batch.coach_id)
    notify(db, [coach.user_id], NotificationType.ANNOUNCEMENT, f"Trial request: {child.full_name}",
           f"{user.full_name} wants to join {batch.name}" + (f". Note: {body.note}" if body.note else ""),
           {"enrollment_id": e.id, "batch_id": batch.id})
    audit(db, user.id, "enrollment", e.id, "trial_request", after={"batch": batch.id, "child": child.id})
    db.commit()
    return e


@router.post("/{batch_id}/students", response_model=AddStudentOut, status_code=201)
def add_student(batch_id: str, body: AddStudentIn, db: DB, user: CurrentUser, coach: CurrentCoach):
    """Coach adds a student by the parent's phone or email. If the parent isn't on the app yet,
    a placeholder account is created; they claim it by signing up with the same email or phone."""
    batch = get_owned_batch(db, coach, batch_id)
    email = (body.parent_email or "").strip().lower() or None
    phone = (body.parent_phone or "").strip().replace(" ", "") or None
    if not email and not phone:
        raise HTTPException(422, "Give the parent's phone or email")
    conds = ([User.email == email] if email else []) + ([User.phone == phone] if phone else [])
    parent = db.scalar(select(User).where(or_(*conds)))
    invited = False
    if not parent:
        invited = True
        parent = User(email=email or f"{phone}@invite.local", phone=phone, full_name=body.parent_name.strip(),
                      password_hash=INVITED)
        parent.roles = [UserRole(role=Role.PARENT)]
        db.add(parent)
        db.flush()
    elif Role.PARENT not in parent.role_names:
        parent.roles.append(UserRole(role=Role.PARENT))
    if not db.scalar(select(CommunityMember.id).where(CommunityMember.user_id == parent.id,
                                                      CommunityMember.community_id == batch.community_id)):
        db.add(CommunityMember(community_id=batch.community_id, user_id=parent.id))
    child = db.scalar(select(Child).join(ParentChild).where(ParentChild.parent_id == parent.id,
                                                            func.lower(Child.full_name) == body.child_name.strip().lower()))
    if not child:
        child = Child(full_name=body.child_name.strip(), date_of_birth=body.date_of_birth)
        child.guardians.append(ParentChild(parent_id=parent.id))
        db.add(child)
        db.flush()
    if db.scalar(select(Enrollment).where(Enrollment.batch_id == batch.id, Enrollment.child_id == child.id,
                                          Enrollment.status.in_(ACTIVE))):
        raise HTTPException(409, f"{child.full_name} is already in this batch")
    plan_id = body.fee_plan_id or batch.default_fee_plan_id
    e = db.scalar(select(Enrollment).where(Enrollment.batch_id == batch.id, Enrollment.child_id == child.id))
    if e:
        e.status, e.end_date, e.fee_plan_id = body.status, None, plan_id
    else:
        e = Enrollment(child_id=child.id, batch_id=batch.id, fee_plan_id=plan_id, status=body.status,
                       start_date=date.today())
        db.add(e)
    db.flush()
    if not invited:
        notify(db, [parent.id], NotificationType.ANNOUNCEMENT, f"{child.full_name} added to {batch.name}",
               f"By {coach.display_name}", {"enrollment_id": e.id})
    audit(db, user.id, "enrollment", e.id, "coach_add", after={"child": child.id, "invited": invited})
    db.commit()
    msg = (f"{child.full_name} added. {body.parent_name} can sign up with this "
           f"{'email' if email else 'phone number'} to see classes and fees." if invited
           else f"{child.full_name} added and {parent.full_name} has been notified.")
    return AddStudentOut(enrollment_id=e.id, child_id=child.id, parent_id=parent.id, parent_invited=invited, message=msg)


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


invites = APIRouter(prefix="/invites", tags=["batches"])


def _invite_batch(db, code: str) -> Batch:
    b = db.scalar(select(Batch).where(Batch.invite_code == code, Batch.is_active.is_(True)))
    if not b:
        raise not_found("Invite")
    return b


@invites.get("/{code}")
def invite_info(code: str, db: DB):
    """Public: what the invite link is for (no login needed)."""
    b = _invite_batch(db, code)
    act = db.get(Activity, b.activity_id)
    coach = db.get(CoachProfile, b.coach_id)
    comm = db.get(Community, b.community_id)
    plan = db.get(FeePlan, b.default_fee_plan_id) if b.default_fee_plan_id else None
    return {"batch": b.name, "activity": act.name, "category": act.category, "coach": coach.display_name,
            "community": comm.name, "community_id": comm.id, "city": comm.city, "days_of_week": b.days_of_week,
            "start_time": b.start_time, "end_time": b.end_time, "venue": b.venue, "min_age": b.min_age,
            "max_age": b.max_age, "fee": to_rupees(plan.amount_paise) if plan else None,
            "fee_type": plan.plan_type if plan else None, "classes_included": plan.classes_included if plan else None,
            **rating_summary(db, coach.id)}


@invites.post("/{code}/join", response_model=EnrollmentOut, status_code=201)
def invite_join(code: str, body: JoinIn, db: DB, user: CurrentUser):
    """Parent joins via the coach's link: enrolled straight away (the coach invited them)."""
    b = _invite_batch(db, code)
    if not is_guardian(db, user, body.child_id):
        raise not_found("Child")
    if not db.scalar(select(CommunityMember.id).where(CommunityMember.user_id == user.id,
                                                      CommunityMember.community_id == b.community_id)):
        db.add(CommunityMember(community_id=b.community_id, user_id=user.id))
    e = db.scalar(select(Enrollment).where(Enrollment.batch_id == b.id, Enrollment.child_id == body.child_id))
    if e and e.status in ACTIVE:
        raise HTTPException(409, "Already in this batch")
    if b.capacity and (db.scalar(select(func.count(Enrollment.id)).where(
            Enrollment.batch_id == b.id, Enrollment.status.in_(ACTIVE))) or 0) >= b.capacity:
        raise HTTPException(409, "This batch is full")
    if e:
        e.status, e.end_date = EnrollmentStatus.ACTIVE, None
    else:
        e = Enrollment(child_id=body.child_id, batch_id=b.id, fee_plan_id=b.default_fee_plan_id,
                       status=EnrollmentStatus.ACTIVE, start_date=date.today())
        db.add(e)
    db.flush()
    child = db.get(Child, body.child_id)
    coach = db.get(CoachProfile, b.coach_id)
    notify(db, [coach.user_id], NotificationType.ANNOUNCEMENT, f"{child.full_name} joined {b.name}",
           f"via your invite link, by {user.full_name}", {"enrollment_id": e.id})
    audit(db, user.id, "enrollment", e.id, "invite_join", after={"batch": b.id, "child": child.id})
    db.commit()
    return e
