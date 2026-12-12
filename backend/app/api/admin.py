"""Minimal administration for the MVP: communities, members, roles, coach approval, activities."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select

from app.core.permissions import DB, CurrentUser, forbidden, is_platform_admin, not_found, require_role
from app.core.security import INVITED
from app.models import (
    Activity, Batch, CoachCommunity, CoachProfile, Community, CommunityMember, Enrollment, Facility, ParentChild, User,
    UserRole,
)
from app.models.enums import CoachApproval, NotificationType, Role, VerificationStatus
from app.schemas.activities import ActivityIn, ActivityOut
from app.schemas.people import CoachApprovalIn, CoachProfileOut, CommunityIn, CommunityOut, MemberIn
from app.services.common import audit, notify

router = APIRouter(tags=["admin"])


def _is_community_admin(user: User, community_id: str) -> bool:
    return is_platform_admin(user) or any(
        r.role == Role.COMMUNITY_ADMIN and r.community_id == community_id for r in user.roles)


@router.post("/communities", response_model=CommunityOut, status_code=201,
             dependencies=[Depends(require_role(Role.PLATFORM_ADMIN))])
def create_community(body: CommunityIn, db: DB):
    c = Community(**body.model_dump())
    db.add(c)
    db.commit()
    return c


@router.get("/communities", response_model=list[CommunityOut])
def list_communities(db: DB, _: CurrentUser):
    return db.scalars(select(Community).order_by(Community.name)).all()


@router.post("/communities/{community_id}/members", status_code=201)
def add_member(community_id: str, body: MemberIn, db: DB, user: CurrentUser):
    if not _is_community_admin(user, community_id):
        raise forbidden()
    if not db.get(Community, community_id):
        raise not_found("Society")
    target = db.get(User, body.user_id) if body.user_id else None
    email = (body.email or "").strip().lower() or None
    phone = (body.phone or "").strip().replace(" ", "") or None
    if not target and (email or phone):
        conds = ([User.email == email] if email else []) + ([User.phone == phone] if phone else [])
        target = db.scalar(select(User).where(or_(*conds)))
        if not target:
            if not body.full_name:
                raise HTTPException(422, "Not on the app yet: give their name to send an invite")
            target = User(email=email or f"{phone}@invite.local", phone=phone, full_name=body.full_name.strip(),
                          password_hash=INVITED)
            db.add(target)
            db.flush()
    if not target:
        raise HTTPException(422, "Give an email or mobile number")
    body.user_id = target.id
    member = db.scalar(select(CommunityMember).where(CommunityMember.community_id == community_id,
                                                     CommunityMember.user_id == target.id))
    if not member:
        db.add(CommunityMember(community_id=community_id, user_id=target.id, unit_number=body.unit_number))
    elif body.unit_number:
        member.unit_number = body.unit_number
    if body.role == Role.COACH:  # associate an existing coach with this society (pre-approved by the admin)
        coach = db.scalar(select(CoachProfile).where(CoachProfile.user_id == target.id))
        if coach:
            link = db.scalar(select(CoachCommunity).where(CoachCommunity.coach_id == coach.id,
                                                          CoachCommunity.community_id == community_id))
            if not link:
                db.add(CoachCommunity(coach_id=coach.id, community_id=community_id,
                                      approval_status=CoachApproval.APPROVED))
            else:
                link.approval_status = CoachApproval.APPROVED
    if body.role:
        if body.role == Role.PLATFORM_ADMIN and not is_platform_admin(user):
            raise forbidden()
        scope = community_id if body.role == Role.COMMUNITY_ADMIN else None
        exists = db.scalar(select(UserRole).where(UserRole.user_id == body.user_id, UserRole.role == body.role,
                                                  UserRole.community_id.is_(scope) if scope is None
                                                  else UserRole.community_id == scope))
        if not exists:
            db.add(UserRole(user_id=body.user_id, role=body.role, community_id=scope))
    audit(db, user.id, "community", community_id, "add_member", after=body.model_dump(mode="json"))
    db.commit()
    return {"detail": "ok", "user_id": target.id, "invited": target.password_hash == INVITED}


@router.post("/communities/{community_id}/facilities", status_code=201)
def add_facility(community_id: str, name: str, db: DB, user: CurrentUser):
    if not _is_community_admin(user, community_id):
        raise forbidden()
    f = Facility(community_id=community_id, name=name)
    db.add(f)
    db.commit()
    return {"id": f.id, "name": f.name}


@router.get("/communities/{community_id}/pending-coaches", response_model=list[CoachProfileOut])
def pending_coaches(community_id: str, db: DB, user: CurrentUser):
    if not _is_community_admin(user, community_id):
        raise forbidden()
    return db.scalars(select(CoachProfile).join(CoachCommunity).where(
        CoachCommunity.community_id == community_id,
        CoachCommunity.approval_status == CoachApproval.PENDING)).all()


@router.post("/communities/{community_id}/coaches/{coach_id}/approval", response_model=CoachProfileOut)
def approve_coach(community_id: str, coach_id: str, body: CoachApprovalIn, db: DB, user: CurrentUser):
    if not _is_community_admin(user, community_id):
        raise forbidden()
    link = db.scalar(select(CoachCommunity).where(CoachCommunity.coach_id == coach_id,
                                                  CoachCommunity.community_id == community_id))
    coach = db.get(CoachProfile, coach_id)
    if not link or not coach:
        raise not_found("Coach in this community")
    if body.approval_status not in set(CoachApproval):
        raise HTTPException(422, "Invalid approval_status")
    before = {"approval": coach.approval_status, "identity": coach.identity_verification,
              "qualification": coach.qualification_verification, "background": coach.background_check}
    link.approval_status = body.approval_status
    if body.approval_status == CoachApproval.APPROVED:
        coach.approval_status = CoachApproval.APPROVED
    comm = db.get(Community, community_id)
    notify(db, [coach.user_id], NotificationType.ANNOUNCEMENT,
           f"{comm.name}: you are {'approved' if body.approval_status == CoachApproval.APPROVED else body.approval_status}",
           None, {"community_id": community_id})
    # Each verification is recorded independently; nothing is implied by approval.
    for field in ("identity_verification", "qualification_verification", "background_check"):
        value = getattr(body, field)
        if value is not None:
            if value not in set(VerificationStatus):
                raise HTTPException(422, f"Invalid {field}")
            setattr(coach, field, value)
    audit(db, user.id, "coach_profile", coach.id, "approval", before=before,
          after=body.model_dump(mode="json"), note=f"community {community_id}")
    db.commit()
    return coach


@router.post("/activities", response_model=ActivityOut, status_code=201)
def create_activity(body: ActivityIn, db: DB, user: CurrentUser):
    if not (is_platform_admin(user) or any(r.role == Role.COMMUNITY_ADMIN for r in user.roles)):
        raise forbidden()
    if db.scalar(select(Activity).where(Activity.name.ilike(body.name))):
        raise HTTPException(409, "Activity exists")
    a = Activity(name=body.name.strip().title(), category=body.category)
    db.add(a)
    db.commit()
    return a


@router.get("/activities", response_model=list[ActivityOut])
def list_activities(db: DB, _: CurrentUser):
    return db.scalars(select(Activity).order_by(Activity.name)).all()


@router.get("/admin/communities")
def admin_communities(db: DB, user: CurrentUser):
    """Societies this user administers (all of them for a platform admin)."""
    if is_platform_admin(user):
        comms = db.scalars(select(Community).order_by(Community.city, Community.name)).all()
    else:
        ids = [r.community_id for r in user.roles if r.role == Role.COMMUNITY_ADMIN and r.community_id]
        comms = db.scalars(select(Community).where(Community.id.in_(ids)).order_by(Community.name)).all() if ids else []
    return [{"id": c.id, "name": c.name, "city": c.city, "pincode": c.pincode} for c in comms]


@router.get("/communities/{community_id}/overview")
def community_overview(community_id: str, db: DB, user: CurrentUser):
    if not _is_community_admin(user, community_id):
        raise forbidden()
    batches = db.scalars(select(Batch).where(Batch.community_id == community_id, Batch.is_active.is_(True))).all()
    bids = [b.id for b in batches]
    by_status = dict(db.execute(select(CoachCommunity.approval_status, func.count()).where(
        CoachCommunity.community_id == community_id).group_by(CoachCommunity.approval_status)).all())
    students = db.scalar(select(func.count(func.distinct(Enrollment.child_id))).where(
        Enrollment.batch_id.in_(bids), Enrollment.status.in_(["active", "trial"]))) if bids else 0
    acts = db.execute(select(Activity.name, func.count(Batch.id)).join(Batch, Batch.activity_id == Activity.id)
                      .where(Batch.id.in_(bids)).group_by(Activity.name)).all() if bids else []
    return {
        "members": db.scalar(select(func.count()).where(CommunityMember.community_id == community_id)),
        "coaches_approved": by_status.get("approved", 0), "coaches_pending": by_status.get("pending", 0),
        "batches": len(batches), "children_enrolled": students or 0,
        "activities": [{"name": n, "batches": c} for n, c in sorted(acts)],
    }


@router.get("/communities/{community_id}/members")
def community_members(community_id: str, db: DB, user: CurrentUser):
    if not _is_community_admin(user, community_id):
        raise forbidden()
    rows = db.execute(select(User, CommunityMember.unit_number).join(CommunityMember, CommunityMember.user_id == User.id)
                      .where(CommunityMember.community_id == community_id).order_by(User.full_name)).all()
    out = []
    for u, unit in rows:
        roles = sorted({r.role for r in u.roles if r.role != Role.COMMUNITY_ADMIN or r.community_id == community_id})
        kids = db.scalar(select(func.count()).where(ParentChild.parent_id == u.id))
        out.append({"id": u.id, "full_name": u.full_name, "email": None if u.email.endswith("@invite.local") else u.email,
                    "phone": u.phone, "unit_number": unit, "roles": roles, "children": kids,
                    "invited": u.password_hash == INVITED})
    return out


@router.get("/communities/{community_id}/coaches")
def community_coaches(community_id: str, db: DB, user: CurrentUser):
    if not _is_community_admin(user, community_id):
        raise forbidden()
    rows = db.execute(select(CoachProfile, CoachCommunity.approval_status, User)
                      .join(CoachCommunity, CoachCommunity.coach_id == CoachProfile.id)
                      .join(User, User.id == CoachProfile.user_id)
                      .where(CoachCommunity.community_id == community_id).order_by(CoachProfile.display_name)).all()
    out = []
    for c, status, u in rows:
        nb = db.scalar(select(func.count(Batch.id)).where(Batch.coach_id == c.id, Batch.community_id == community_id))
        out.append({"id": c.id, "display_name": c.display_name, "name": u.full_name, "phone": u.phone, "email": u.email,
                    "experience_years": c.experience_years, "qualifications": c.qualifications, "bio": c.bio,
                    "status": status, "identity_verification": c.identity_verification,
                    "qualification_verification": c.qualification_verification,
                    "background_check": c.background_check, "batches": nb})
    return sorted(out, key=lambda x: (x["status"] != "pending", x["display_name"]))


@router.post("/admin/reminders/run")
def run_reminders(db: DB, user: CurrentUser):
    """Run the reminder sweep now (it also runs automatically every few minutes)."""
    if not (is_platform_admin(user) or any(r.role == Role.COMMUNITY_ADMIN for r in user.roles)):
        raise forbidden()
    from app.services.reminders import run  # noqa: PLC0415

    return run(db)


@router.get("/admin/outbox")
def outbox(db: DB, user: CurrentUser, community_id: str | None = None, limit: int = 50):
    """Recent WhatsApp messages for residents of a society (all societies for the platform admin)."""
    from app.models import OutboundMessage  # noqa: PLC0415

    q = select(OutboundMessage, User.full_name).join(User, User.id == OutboundMessage.user_id)
    if community_id or not is_platform_admin(user):
        if not community_id or not _is_community_admin(user, community_id):
            raise forbidden()
        q = q.where(OutboundMessage.user_id.in_(select(CommunityMember.user_id).where(
            CommunityMember.community_id == community_id)))
    rows = db.execute(q.order_by(OutboundMessage.created_at.desc()).limit(min(limit, 200))).all()
    return [{"to": name, "phone": m.to_phone, "kind": m.kind, "body": m.body, "status": m.status,
             "error": m.error, "created_at": m.created_at} for m, name in rows]
