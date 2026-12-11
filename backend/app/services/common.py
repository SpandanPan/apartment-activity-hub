"""Cross-cutting helpers: audit trail, human-readable numbering, notifications."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, Counter, Notification, ParentChild


def audit(db: Session, actor_id: str | None, entity: str, entity_id: str, action: str,
          before: dict | None = None, after: dict | None = None, note: str | None = None) -> None:
    db.add(AuditLog(actor_id=actor_id, entity=entity, entity_id=entity_id, action=action,
                    before=before, after=after, note=note))


def next_number(db: Session, prefix: str) -> str:
    """INV-2026-000001 style numbers. Row lock keeps it safe on Postgres."""
    year = date.today().year
    key = f"{prefix}-{year}"
    counter = db.scalar(select(Counter).where(Counter.name == key).with_for_update())
    if counter is None:
        counter = Counter(name=key, value=0)
        db.add(counter)
    counter.value += 1
    db.flush()
    return f"{key}-{counter.value:06d}"


def guardian_ids(db: Session, child_id: str) -> list[str]:
    return list(db.scalars(select(ParentChild.parent_id).where(ParentChild.child_id == child_id)))


def notify(db: Session, user_ids: list[str] | set[str], type_: str, title: str,
           body: str | None = None, data: dict | None = None) -> None:
    for uid in set(user_ids):
        db.add(Notification(user_id=uid, type=type_, title=title, body=body, data=data or {}))
