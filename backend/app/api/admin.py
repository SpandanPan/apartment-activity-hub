"""Minimal administration for the MVP: communities, members, roles, coach approval, activities."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.core.permissions import DB, CurrentUser, forbidden, is_platform_admin, not_found, require_role
from app.models import Activity, CoachCommunity, CoachProfile, Community, CommunityMember, Facility, User, UserRole
from app.models.enums import CoachApproval, Role, VerificationStatus
from app.schemas.activities import ActivityIn, ActivityOut
from app.schemas.people import CoachApprovalIn, CoachProfileOut, CommunityIn, CommunityOut, MemberIn
from app.services.common import audit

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
    if not db.get(Community, community_id) or not db.get(User, body.user_id):
        raise not_found("Community or user")
    if not db.scalar(select(CommunityMember).where(CommunityMember.community_id == community_id,
                                                   CommunityMember.user_id == body.user_id)):
        db.add(CommunityMember(community_id=community_id, user_id=body.user_id, unit_number=body.unit_number))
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
    return {"detail": "ok"}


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
