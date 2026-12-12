from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import CoachReview


def rating_summary(db: Session, coach_id: str) -> dict:
    avg, n = db.execute(select(func.avg(CoachReview.rating), func.count(CoachReview.id))
                        .where(CoachReview.coach_id == coach_id)).one()
    return {"rating": round(float(avg), 1) if avg is not None else None, "rating_count": n}
