from datetime import datetime, timezone

from fastapi import APIRouter
from sqlalchemy import or_, select

from app.core.permissions import DB, CurrentCoach, CurrentUser, child_ids_for_parent, get_owned_batch, not_found
from app.models import Announcement, Batch, CoachProfile, Enrollment, Notification
from app.models.enums import EnrollmentStatus, NotificationType
from app.schemas.comms import AnnouncementIn, AnnouncementOut, NotificationOut
from app.services.common import guardian_ids, notify

router = APIRouter(tags=["announcements & notifications"])
ACTIVE = (EnrollmentStatus.ACTIVE, EnrollmentStatus.TRIAL)


@router.post("/announcements", response_model=AnnouncementOut, status_code=201)
def create_announcement(body: AnnouncementIn, db: DB, user: CurrentUser, coach: CurrentCoach):
    if body.batch_id:
        batch_ids = [get_owned_batch(db, coach, body.batch_id).id]
    else:
        batch_ids = list(db.scalars(select(Batch.id).where(Batch.coach_id == coach.id, Batch.is_active.is_(True))))
    a = Announcement(coach_id=coach.id, batch_id=body.batch_id, title=body.title, body=body.body, created_by=user.id)
    db.add(a)
    db.flush()
    recipients: set[str] = set()
    for cid in db.scalars(select(Enrollment.child_id).where(Enrollment.batch_id.in_(batch_ids),
                                                            Enrollment.status.in_(ACTIVE))):
        recipients.update(guardian_ids(db, cid))
    notify(db, recipients, NotificationType.ANNOUNCEMENT, f"{coach.display_name}: {body.title}", body.body,
           {"announcement_id": a.id})
    db.commit()
    return a


@router.get("/announcements", response_model=list[AnnouncementOut])
def list_announcements(db: DB, user: CurrentUser, limit: int = 50):
    coach_id = db.scalar(select(CoachProfile.id).where(CoachProfile.user_id == user.id))
    child_ids = child_ids_for_parent(db, user)
    conds = [Announcement.coach_id == coach_id] if coach_id else []
    if child_ids:
        batch_ids = select(Enrollment.batch_id).where(Enrollment.child_id.in_(child_ids))
        coach_ids = select(Batch.coach_id).where(Batch.id.in_(batch_ids))
        conds += [Announcement.batch_id.in_(batch_ids),
                  Announcement.batch_id.is_(None) & Announcement.coach_id.in_(coach_ids)]
    if not conds:
        return []
    return db.scalars(select(Announcement).where(or_(*conds))
                      .order_by(Announcement.created_at.desc()).limit(min(limit, 200))).all()


@router.get("/notifications", response_model=list[NotificationOut])
def my_notifications(db: DB, user: CurrentUser, unread_only: bool = False, limit: int = 50):
    q = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        q = q.where(Notification.is_read.is_(False))
    return db.scalars(q.order_by(Notification.created_at.desc()).limit(min(limit, 200))).all()


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: str, db: DB, user: CurrentUser):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise not_found("Notification")
    n.is_read, n.read_at = True, datetime.now(timezone.utc)
    db.commit()
    return n
