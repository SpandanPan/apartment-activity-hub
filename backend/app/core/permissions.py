"""Auth dependencies and row-level access checks.

Every read of child data goes through these helpers: a parent sees only their
own children; a coach sees only children enrolled in their batches.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.database import get_db
from app.models import Batch, CoachProfile, Enrollment, ParentChild, User
from app.models.enums import CoachApproval, Role

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")

DB = Annotated[Session, Depends(get_db)]


def get_current_user(db: DB, token: Annotated[str, Depends(oauth2_scheme)]) -> User:
    user_id = decode_access_token(token)
    user = db.get(User, user_id) if user_id else None
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token",
                            headers={"WWW-Authenticate": "Bearer"})
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def forbidden(msg: str = "Not allowed") -> HTTPException:
    return HTTPException(status.HTTP_403_FORBIDDEN, msg)


def not_found(what: str = "Resource") -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} not found")


def is_platform_admin(user: User) -> bool:
    return Role.PLATFORM_ADMIN in user.role_names


def require_role(*roles: Role):
    def dep(user: CurrentUser) -> User:
        if is_platform_admin(user) or user.role_names & {r.value for r in roles}:
            return user
        raise forbidden(f"Requires role: {', '.join(roles)}")

    return dep


def get_coach_profile(db: Session, user: User, require_approved: bool = False) -> CoachProfile:
    coach = db.scalar(select(CoachProfile).where(CoachProfile.user_id == user.id))
    if not coach:
        raise forbidden("You need a coach profile for this action")
    if require_approved and coach.approval_status != CoachApproval.APPROVED:
        raise forbidden("Your coach profile is awaiting approval")
    return coach


def current_coach(db: DB, user: CurrentUser) -> CoachProfile:
    return get_coach_profile(db, user, require_approved=True)


CurrentCoach = Annotated[CoachProfile, Depends(current_coach)]


def child_ids_for_parent(db: Session, user: User) -> list[str]:
    return list(db.scalars(select(ParentChild.child_id).where(ParentChild.parent_id == user.id)))


def is_guardian(db: Session, user: User, child_id: str) -> bool:
    return db.scalar(
        select(ParentChild.id).where(ParentChild.parent_id == user.id, ParentChild.child_id == child_id)
    ) is not None


def coach_teaches_child(db: Session, user: User, child_id: str) -> bool:
    return db.scalar(
        select(Enrollment.id)
        .join(Batch, Batch.id == Enrollment.batch_id)
        .join(CoachProfile, CoachProfile.id == Batch.coach_id)
        .where(Enrollment.child_id == child_id, CoachProfile.user_id == user.id)
    ) is not None


def assert_can_view_child(db: Session, user: User, child_id: str) -> None:
    if is_platform_admin(user) or is_guardian(db, user, child_id) or coach_teaches_child(db, user, child_id):
        return
    raise not_found("Child")  # don't leak existence


def assert_guardian(db: Session, user: User, child_id: str) -> None:
    if not (is_guardian(db, user, child_id) or is_platform_admin(user)):
        raise not_found("Child")


def get_owned_batch(db: Session, coach: CoachProfile, batch_id: str) -> Batch:
    batch = db.get(Batch, batch_id)
    if not batch or batch.coach_id != coach.id:
        raise not_found("Batch")
    return batch
