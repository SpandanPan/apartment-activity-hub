from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import or_, select

from app.core.permissions import DB, CurrentUser
from app.core.security import (INVITED, OTP_ONLY, create_access_token, create_signup_token, decode_signup_token,
                               hash_password, verify_password)
from app.models import Community, CommunityMember, User, UserRole
from app.models.enums import Role
from app.config import get_settings
from app.schemas.people import (LoginIn, MeUpdate, OtpRegisterIn, OtpRequestIn, OtpVerifyIn, OtpVerifyOut, RegisterIn,
                                TokenOut, UserOut)
from app.services import otp as otp_svc

router = APIRouter(prefix="/auth", tags=["auth"])

SELF_SERVICE_ROLES = {Role.PARENT, Role.COACH}


def user_out(user: User) -> UserOut:
    shown_email = None if (user.email or "").endswith(".local") else user.email  # placeholder for phone-only accounts
    return UserOut(id=user.id, email=shown_email, full_name=user.full_name, phone=user.phone,
                   roles=sorted(user.role_names), whatsapp_opt_in=user.whatsapp_opt_in)


def _create_or_claim(db, *, email: str | None, full_name: str, phone: str | None, password_hash: str,
                     roles: set, community_id: str | None, whatsapp_opt_in: bool, claim_by_phone_only: bool = False) -> User:
    if not roles <= SELF_SERVICE_ROLES:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin roles are assigned by an administrator")
    by_phone = otp_svc.find_user_by_phone(db, phone) if phone else None
    by_email = db.scalar(select(User).where(User.email == email.lower())) if email else None
    if by_email and by_phone and by_email.id != by_phone.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "That email belongs to another account")
    existing = by_phone or by_email
    if existing and existing.password_hash != INVITED:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email or phone already exists")
    if existing and claim_by_phone_only and not by_phone:
        raise HTTPException(status.HTTP_409_CONFLICT, "That email belongs to another account")
    if existing:  # a coach or admin added this person earlier: claim the account and keep their children
        user = existing
        user.full_name, user.password_hash, user.whatsapp_opt_in = full_name, password_hash, whatsapp_opt_in
        if email:
            user.email = email.lower()
        user.phone = phone or user.phone
        for r in roles - user.role_names:
            user.roles.append(UserRole(role=r))
    else:
        user = User(email=(email or f"{phone}@phone.local").lower(), full_name=full_name, phone=phone,
                    password_hash=password_hash, whatsapp_opt_in=whatsapp_opt_in)
        user.roles = [UserRole(role=r) for r in roles]
        db.add(user)
    db.flush()
    if community_id:
        if not db.get(Community, community_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Community not found")
        if not db.scalar(select(CommunityMember).where(CommunityMember.community_id == community_id,
                                                       CommunityMember.user_id == user.id)):
            db.add(CommunityMember(community_id=community_id, user_id=user.id))
    db.commit()
    return user


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn, db: DB):
    """Email + password sign-up (kept for the API and demo accounts; the app uses phone OTP)."""
    phone = otp_svc.normalize_phone(body.phone) if body.phone else None
    if body.phone and not phone:
        raise HTTPException(422, "Enter a 10-digit Indian mobile number")
    user = _create_or_claim(db, email=body.email, full_name=body.full_name, phone=phone,
                            password_hash=hash_password(body.password), roles=set(body.roles),
                            community_id=body.community_id, whatsapp_opt_in=body.whatsapp_opt_in)
    return user_out(user)


# ------------------------------------------------------------------ phone OTP login
@router.post("/otp/request")
def otp_request(body: OtpRequestIn, db: DB):
    """Send a 6-digit code. Works for new and existing numbers alike (doesn't reveal which)."""
    phone = otp_svc.normalize_phone(body.phone)
    if not phone:
        raise HTTPException(422, "Enter a 10-digit Indian mobile number")
    code = otp_svc.request_code(db, phone)
    s = get_settings()
    out = {"sent": True, "phone": phone, "expires_in_seconds": s.otp_ttl_minutes * 60,
           "channel": "whatsapp" if s.otp_provider == "whatsapp" else "demo"}
    if s.otp_provider == "log":
        out["demo_code"] = code  # demo only: shown on screen because nothing is actually sent
    return out


@router.post("/otp/verify", response_model=OtpVerifyOut)
def otp_verify(body: OtpVerifyIn, db: DB):
    phone = otp_svc.normalize_phone(body.phone)
    if not phone:
        raise HTTPException(422, "Enter a 10-digit Indian mobile number")
    otp_svc.verify_code(db, phone, body.code)
    user = otp_svc.find_user_by_phone(db, phone)
    if user and user.password_hash != INVITED:
        if not user.is_active:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "This account is switched off. Contact support.")
        return OtpVerifyOut(new_user=False, access_token=create_access_token(user.id))
    # new number, or someone a coach added who hasn't signed up yet
    return OtpVerifyOut(new_user=True, signup_token=create_signup_token(phone),
                        full_name=user.full_name if user else None)


@router.post("/otp/register", response_model=TokenOut, status_code=201)
def otp_register(body: OtpRegisterIn, db: DB):
    phone = decode_signup_token(body.signup_token)
    if not phone:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Your code has expired. Verify your number again.")
    user = _create_or_claim(db, email=body.email, full_name=body.full_name, phone=phone, password_hash=OTP_ONLY,
                            roles=set(body.roles), community_id=body.community_id,
                            whatsapp_opt_in=body.whatsapp_opt_in, claim_by_phone_only=True)
    return TokenOut(access_token=create_access_token(user.id))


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
