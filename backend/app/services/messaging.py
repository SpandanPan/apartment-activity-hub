"""Outbound WhatsApp messages.

Everything goes through an outbox table first (so reminders are deduplicated, auditable and
retryable), then a provider sends it:

* ``log``  - demo mode. Messages are stored and marked sent, nothing leaves the machine.
* ``meta`` - WhatsApp Cloud API. Business-initiated messages outside a 24h user session must use
  pre-approved templates; this sends a plain text body, which works for testing with your own
  numbers. Swap in template sends before production.
"""

import logging
import re
from datetime import datetime, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import OutboundMessage, User

log = logging.getLogger(__name__)


def e164(phone: str | None) -> str | None:
    d = re.sub(r"\D", "", phone or "")
    if len(d) == 10:
        return "91" + d
    return d or None


def enqueue(db: Session, user: User, kind: str, body: str, dedupe_key: str | None = None) -> OutboundMessage | None:
    """Queue one WhatsApp message. Returns None if it is a duplicate."""
    if dedupe_key and db.scalar(select(OutboundMessage.id).where(OutboundMessage.dedupe_key == dedupe_key)):
        return None
    msg = OutboundMessage(user_id=user.id, to_phone=e164(user.phone), kind=kind, body=body, dedupe_key=dedupe_key)
    if not user.whatsapp_opt_in:
        msg.status, msg.error = "skipped", "User opted out of WhatsApp"
    elif not msg.to_phone:
        msg.status, msg.error = "skipped", "No mobile number"
    try:
        with db.begin_nested():
            db.add(msg)
    except IntegrityError:  # raced with another sweep
        return None
    return msg


def _send_meta(msg: OutboundMessage) -> str:
    s = get_settings()
    if not (s.whatsapp_token and s.whatsapp_phone_number_id):
        raise RuntimeError("WHATSAPP_TOKEN / WHATSAPP_PHONE_NUMBER_ID not set")
    r = httpx.post(f"https://graph.facebook.com/v20.0/{s.whatsapp_phone_number_id}/messages",
                   headers={"Authorization": f"Bearer {s.whatsapp_token}"}, timeout=15,
                   json={"messaging_product": "whatsapp", "to": msg.to_phone, "type": "text",
                         "text": {"body": msg.body}})
    r.raise_for_status()
    return r.json()["messages"][0]["id"]


def flush(db: Session, limit: int = 200) -> dict:
    """Send queued messages through the configured provider."""
    provider = get_settings().whatsapp_provider
    counts = {"sent": 0, "failed": 0}
    for msg in db.scalars(select(OutboundMessage).where(OutboundMessage.status == "queued")
                          .order_by(OutboundMessage.created_at).limit(limit)):
        msg.provider = provider
        try:
            msg.provider_ref = _send_meta(msg) if provider == "meta" else f"log-{msg.id[:8]}"
            msg.status, msg.sent_at = "sent", datetime.now(timezone.utc)
            counts["sent"] += 1
            if provider == "log":
                log.info("WhatsApp (demo) to %s: %s", msg.to_phone, msg.body)
        except Exception as exc:  # noqa: BLE001 - provider errors are recorded, not raised
            msg.status, msg.error = "failed", str(exc)[:500]
            counts["failed"] += 1
    db.commit()
    return counts
