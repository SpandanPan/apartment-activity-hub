from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import or_, select

from app.core.permissions import DB, CurrentUser
from app.core.security import INVITED, create_access_token, hash_password, verify_password
from app.models import Community, CommunityMember, User, UserRole
from app.models.enums import Role
from app.schemas.people import LoginIn, MeUpdate, RegisterIn, TokenOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

SELF_SERVICE_ROLES = {Role.PARENT, Role.COACH}


def user_out(user: User) -> UserOut:
    return UserOut(id=user.id, email=user.email, full_name=user.full_name, phone=user.phone,
                   roles=sorted(user.role_names), whatsapp_opt_in=user.whatsapp_opt_in)


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn, db: DB):
    roles = set(body.roles)
    if not roles <= SELF_SERVICE_ROLES:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin roles are assigned by an administrator")
    conds = [User.email == body.email.lower()] + ([User.phone == body.phone] if body.phone else [])
    existing = db.scalar(select(User).where(or_(*conds)))
    if existing and existing.password_hash != INVITED:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email or phone already exists")
    if existing:  # a coach added this parent earlier: claim the account and keep their children
        # NOTE(MVP): claiming is by email/phone match only; add an OTP check before production.
        user = existing
        user.email, user.full_name, user.password_hash = body.email.lower(), body.full_name, hash_password(body.password)
        user.phone = body.phone or user.phone
        user.whatsapp_opt_in = body.whatsapp_opt_in
        for r in roles - user.role_names:
            user.roles.append(UserRole(role=r))
    else:
        user = User(email=body.email.lower(), full_name=body.full_name, phone=body.phone,
                    password_hash=hash_password(body.password), whatsapp_opt_in=body.whatsapp_opt_in)
        user.roles = [UserRole(role=r) for r in roles]
        db.add(user)
    db.flush()
    if body.community_id:
        if not db.get(Community, body.community_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Community not found")
        if not db.scalar(select(CommunityMember).where(CommunityMember.community_id == body.community_id,
                                                       CommunityMember.user_id == user.id)):
            db.add(CommunityMember(community_id=body.community_id, user_id=user.id))
    db.commit()
    return user_out(user)


def _login(db, email: str, password: str) -> TokenOut:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if not user or not user.is_active or not verify_password(password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    return TokenOut(access_token=create_access_token(user.id))


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: DB):
    return _login(db, body.email, body.password)


@router.post("/token", response_model=TokenOut, include_in_schema=False)
def token(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DB):
    """OAuth2 form endpoint so the Swagger 'Authorize' button works."""
    return _login(db, form.username, form.password)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user_out(user)


@router.get("/communities")
def public_communities(db: DB):
    """Names only, for the sign-up screen."""
    return [{"id": c.id, "name": c.name, "city": c.city} for c in db.scalars(select(Community).order_by(Community.name))]


@router.patch("/me", response_model=UserOut)
def update_me(body: MeUpdate, db: DB, user: CurrentUser):
    if body.phone and body.phone != user.phone and db.scalar(select(User.id).where(User.phone == body.phone)):
        raise HTTPException(status.HTTP_409_CONFLICT, "That mobile number is used by another account")
    for k, v in body.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(user, k, v)
    db.commit()
    return user_out(user)
