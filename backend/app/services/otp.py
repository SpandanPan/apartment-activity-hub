"""One-time codes for phone login.

Only an HMAC of each code is stored. A code lasts a few minutes, allows a few wrong
attempts, and a phone can ask for only a few codes in ten minutes. In demo mode
(OTP_PROVIDER=log) the code is returned to the app so it can be shown on screen.
"""

import hashlib
import hmac
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import OtpCode, User

log = logging.getLogger("otp")


def normalize_phone(raw: str | None) -> str | None:
    """Indian mobile to 10 digits: '+91 98450 11111', '098450-11111' -> '9845011111'."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits if re.fullmatch(r"[6-9]\d{9}", digits) else None


def phone_variants(phone: str) -> list[str]:
    """Ways an existing account may have stored the same number."""
    return [phone, "+91" + phone, "91" + phone, "0" + phone, "+91 " + phone]


def find_user_by_phone(db: Session, phone: str) -> User | None:
    return db.scalar(select(User).where(User.phone.in_(phone_variants(phone))))


def _hash(phone: str, code: str) -> str:
    key = get_settings().jwt_secret.encode()
    return hmac.new(key, f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _send_whatsapp(phone: str, code: str) -> None:
    s = get_settings()
    if not (s.whatsapp_token and s.whatsapp_phone_number_id):
        raise RuntimeError("WHATSAPP_TOKEN / WHATSAPP_PHONE_NUMBER_ID not set")
    # Meta requires an approved "authentication" template for OTPs; its name is "login_code" here.
    r = httpx.post(
        f"https://graph.facebook.com/v20.0/{s.whatsapp_phone_number_id}/messages",
        headers={"Authorization": f"Bearer {s.whatsapp_token}"}, timeout=15,
        json={"messaging_product": "whatsapp", "to": "91" + phone, "type": "template",
              "template": {"name": "login_code", "language": {"code": "en"},
                           "components": [{"type": "body", "parameters": [{"type": "text", "text": code}]},
                                          {"type": "button", "sub_type": "url", "index": "0",
                                           "parameters": [{"type": "text", "text": code}]}]}})
    r.raise_for_status()


def request_code(db: Session, phone: str) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    recent = db.scalar(select(func.count(OtpCode.id)).where(
        OtpCode.phone == phone, OtpCode.created_at >= now - timedelta(minutes=10)))
    if recent >= s.otp_max_requests_per_10_min:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many codes requested. Try again in 10 minutes.")
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(OtpCode(phone=phone, code_hash=_hash(phone, code), expires_at=now + timedelta(minutes=s.otp_ttl_minutes)))
    db.commit()
    if s.otp_provider == "whatsapp":
        try:
            _send_whatsapp(phone, code)
        except Exception as e:  # noqa: BLE001
            log.warning("OTP send failed for %s: %s", phone[-4:], e)
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Couldn't send the code. Try again in a minute.")
    else:
        log.info("Demo OTP for ******%s: %s", phone[-4:], code)
    return code


def verify_code(db: Session, phone: str, code: str) -> None:
    """Raise 400 unless the latest unused code for this phone matches."""
    s = get_settings()
    now = datetime.now(timezone.utc)
    otp = db.scalar(select(OtpCode).where(OtpCode.phone == phone, OtpCode.consumed_at.is_(None))
                    .order_by(OtpCode.created_at.desc()))
    if not otp or _aware(otp.expires_at) < now:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This code has expired. Ask for a new one.")
    if otp.attempts >= s.otp_max_attempts:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Too many wrong tries. Ask for a new code.")
    if not hmac.compare_digest(otp.code_hash, _hash(phone, re.sub(r"\D", "", code or ""))):
        otp.attempts += 1
        db.commit()
        left = s.otp_max_attempts - otp.attempts
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            f"That code isn't right. {left} {'try' if left == 1 else 'tries'} left." if left else
                            "Too many wrong tries. Ask for a new code.")
    otp.consumed_at = now
    db.commit()
