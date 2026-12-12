from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import get_settings


INVITED = "!invited"  # placeholder hash: account created by a coach, not yet claimed


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


def create_access_token(user_id: str) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload = {"sub": user_id, "iat": now, "exp": now + timedelta(minutes=s.access_token_minutes)}
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)


def decode_access_token(token: str) -> str | None:
    s = get_settings()
    try:
        return jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm]).get("sub")
    except jwt.PyJWTError:
        return None


OTP_ONLY = "!otp"  # placeholder hash: account signs in with a phone code only


def create_signup_token(phone: str) -> str:
    """Short-lived proof that this phone number was verified by OTP."""
    s = get_settings()
    now = datetime.now(timezone.utc)
    return jwt.encode({"phone": phone, "purpose": "signup", "iat": now, "exp": now + timedelta(minutes=20)},
                      s.jwt_secret, algorithm=s.jwt_algorithm)


def decode_signup_token(token: str) -> str | None:
    s = get_settings()
    try:
        data = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
    except jwt.PyJWTError:
        return None
    return data.get("phone") if data.get("purpose") == "signup" else None
