from datetime import date, timedelta

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.core.permissions import DB, CurrentCoach, CurrentUser, forbidden, get_coach_profile, not_found
from app.models import (
    Batch, ClassSession, CoachCommunity, CoachProfile, Community, Enrollment, FeePlan, Invoice, Payment,
    CoachReview, ParentChild, ProgressLevel, StudentProgress, User, UserRole,
)
from app.models.enums import (
    CoachApproval, EnrollmentStatus, InvoiceStatus, NotificationType, PaymentStatus, Role, SessionStatus,
)
from app.schemas.activities import FeePlanIn, FeePlanOut, ProgressIn, ProgressLevelIn, ProgressLevelOut, ProgressOut
from app.schemas.common import to_paise, to_rupees
from app.schemas.people import CoachProfileIn, CoachProfileOut, CoachProfileUpdate
from app.services.attendance import enrollment_stats
from app.services.billing import invoice_balance_paise
from app.services.common import audit, guardian_ids, notify
from app.services.reviews import rating_summary

router = APIRouter(prefix="/coaches", tags=["coaches"])


@router.post("", response_model=CoachProfileOut, status_code=201)
def create_coach_profile(body: CoachProfileIn, db: DB, user: CurrentUser):
    if db.scalar(select(CoachProfile).where(CoachProfile.user_id == user.id)):
        raise HTTPException(409, "Coach profile already exists")
    if Role.COACH not in user.role_names:
        db.add(UserRole(user_id=user.id, role=Role.COACH))  # parents can become coaches too
    coach = CoachProfile(user_id=user.id, display_name=body.display_name, bio=body.bio,
                         experience_years=body.experience_years, qualifications=body.qualifications,
                         upi_payee_names=",".join(body.upi_payee_names) or None, upi_vpa=body.upi_vpa)
    for cid in body.community_ids:
        if not db.get(Community, cid):
            raise not_found("Community")
        coach.communities.append(CoachCommunity(community_id=cid, approval_status=CoachApproval.PENDING))
    db.add(coach)
    db.commit()
    return coach


@router.get("/me", response_model=CoachProfileOut)
def my_profile(db: DB, user: CurrentUser):
    return get_coach_profile(db, user)


@router.patch("/me", response_model=CoachProfileOut)
def update_my_profile(body: CoachProfileUpdate, db: DB, user: CurrentUser):
    coach = get_coach_profile(db, user)
    data = body.model_dump(exclude_unset=True)
    if "upi_payee_names" in data:
        data["upi_payee_names"] = ",".join(n.strip() for n in data["upi_payee_names"] or [] if n.strip()) or None
    for k, v in data.items():
        setattr(coach, k, v)
    audit(db, user.id, "coach_profile", coach.id, "update", after={k: str(v) for k, v in data.items()})
    db.commit()
    return coach


@router.get("/me/full")
def my_full_profile(db: DB, user: CurrentUser):
    c = get_coach_profile(db, user)
    return {"id": c.id, "display_name": c.display_name, "bio": c.bio, "experience_years": c.experience_years,
            "qualifications": c.qualifications, "upi_vpa": c.upi_vpa,
            "upi_payee_names": [n for n in (c.upi_payee_names or "").split(",") if n],
            "approval_status": c.approval_status, "identity_verification": c.identity_verification,
            "qualification_verification": c.qualification_verification, "background_check": c.background_check}


@router.get("/me/reports")
def coach_reports(db: DB, coach: CurrentCoach, months: int = 6):
    """Revenue by month (coach-confirmed payments) and attendance by batch for this and last month."""
    today = date.today()
    out_months = []
    y, m = today.year, today.month
    for _ in range(max(1, min(months, 12))):
        start = date(y, m, 1)
        end = date(y + (m == 12), m % 12 + 1, 1)
        total = db.scalar(select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
            Payment.coach_id == coach.id, Payment.status == PaymentStatus.VERIFIED,
            Payment.paid_on >= start, Payment.paid_on < end)) or 0
        billed = db.scalar(select(func.coalesce(func.sum(Invoice.amount_paise), 0)).where(
            Invoice.coach_id == coach.id, Invoice.status == InvoiceStatus.ISSUED,
            Invoice.due_date >= start, Invoice.due_date < end)) or 0
        out_months.append({"month": start.strftime("%b %Y"), "received": to_rupees(total), "billed": to_rupees(billed)})
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    out_months.reverse()

    def month_bounds(offset):
        yy, mm = today.year, today.month - offset
        while mm <= 0:
            mm += 12
            yy -= 1
        s_ = date(yy, mm, 1)
        e_ = date(yy + (mm == 12), mm % 12 + 1, 1)
        return s_, min(e_ - timedelta(days=1), today)

    batches = []
    for b in db.scalars(select(Batch).where(Batch.coach_id == coach.id, Batch.is_active.is_(True)).order_by(Batch.name)):
        row = {"batch_id": b.id, "batch": b.name}
        for key, off in (("this_month", 0), ("last_month", 1)):
            s_, e_ = month_bounds(off)
            p = a = ex = held = 0
            for enr in db.scalars(select(Enrollment).where(Enrollment.batch_id == b.id)):
                st = enrollment_stats(db, enr, s_, e_, today)
                p, a, ex = p + st.present, a + st.absent, ex + st.excused
                held = max(held, st.conducted)
            row[key] = {"classes_held": held, "present": p, "absent": a, "excused": ex,
                        "attendance_pct": round(100 * p / (p + a + ex), 1) if (p + a + ex) else None}
        row["students"] = db.scalar(select(func.count(Enrollment.id)).where(
            Enrollment.batch_id == b.id, Enrollment.status.in_([EnrollmentStatus.ACTIVE, EnrollmentStatus.TRIAL])))
        batches.append(row)
    outstanding = sum(invoice_balance_paise(db, i) for i in db.scalars(
        select(Invoice).where(Invoice.coach_id == coach.id, Invoice.status == InvoiceStatus.ISSUED)))
    return {"months": out_months, "batches": batches, "outstanding": to_rupees(outstanding)}


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1000)


@router.get("/{coach_id}/reviews")
def coach_reviews(coach_id: str, db: DB, user: CurrentUser):
    if not db.get(CoachProfile, coach_id):
        raise not_found("Coach")
    rows = db.execute(select(CoachReview, User.full_name).join(User, User.id == CoachReview.parent_id)
                      .where(CoachReview.coach_id == coach_id).order_by(CoachReview.updated_at.desc()).limit(50)).all()
    mine = next((r for r, _ in rows if r.parent_id == user.id), None)
    return {**rating_summary(db, coach_id),
            "can_review": _can_review(db, user, coach_id),
            "my_review": {"rating": mine.rating, "comment": mine.comment} if mine else None,
            "reviews": [{"rating": r.rating, "comment": r.comment, "by": name.split()[0] + " " + (name.split()[-1][0] + "." if len(name.split()) > 1 else ""),
                         "date": r.updated_at.date().isoformat()} for r, name in rows]}


def _can_review(db, user: User, coach_id: str) -> bool:
    """Verified parents only: a child of theirs is or was enrolled in one of this coach's batches."""
    return db.scalar(select(Enrollment.id).join(Batch, Batch.id == Enrollment.batch_id)
                     .join(ParentChild, ParentChild.child_id == Enrollment.child_id)
                     .where(Batch.coach_id == coach_id, ParentChild.parent_id == user.id)) is not None


@router.post("/{coach_id}/reviews", status_code=201)
def review_coach(coach_id: str, body: ReviewIn, db: DB, user: CurrentUser):
    coach = db.get(CoachProfile, coach_id)
    if not coach:
        raise not_found("Coach")
    if coach.user_id == user.id:
        raise HTTPException(403, "You can't rate yourself")
    if not _can_review(db, user, coach_id):
        raise HTTPException(403, "Only parents whose child attends this coach's classes can rate them")
    r = db.scalar(select(CoachReview).where(CoachReview.coach_id == coach_id, CoachReview.parent_id == user.id))
    if r:
        r.rating, r.comment = body.rating, body.comment
    else:
        r = CoachReview(coach_id=coach_id, parent_id=user.id, rating=body.rating, comment=body.comment)
        db.add(r)
    audit(db, user.id, "coach_review", coach_id, "rate", after={"rating": body.rating})
    db.commit()
    return rating_summary(db, coach_id)


@router.get("/{coach_id}", response_model=CoachProfileOut)
def get_coach(coach_id: str, db: DB, _: CurrentUser):
    coach = db.get(CoachProfile, coach_id)
    if not coach:
        raise not_found("Coach")
    return coach


# ------------------------------------------------------------------ fee plans
def _plan_out(p: FeePlan) -> FeePlanOut:
    return FeePlanOut(id=p.id, name=p.name, plan_type=p.plan_type, amount=to_rupees(p.amount_paise),
                      classes_included=p.classes_included, validity_days=p.validity_days, is_active=p.is_active)


@router.post("/me/fee-plans", response_model=FeePlanOut, status_code=201)
def create_fee_plan(body: FeePlanIn, db: DB, coach: CurrentCoach):
    if body.plan_type == "package" and not body.classes_included:
        raise HTTPException(422, "Package plans need classes_included")
    p = FeePlan(coach_id=coach.id, name=body.name, plan_type=body.plan_type, amount_paise=to_paise(body.amount),
                classes_included=body.classes_included, validity_days=body.validity_days)
    db.add(p)
    db.commit()
    return _plan_out(p)


@router.get("/me/fee-plans", response_model=list[FeePlanOut])
def list_fee_plans(db: DB, coach: CurrentCoach):
    return [_plan_out(p) for p in db.scalars(select(FeePlan).where(FeePlan.coach_id == coach.id))]


# ------------------------------------------------------------------- progress
@router.post("/me/progress-levels", response_model=ProgressLevelOut, status_code=201)
def create_level(body: ProgressLevelIn, db: DB, coach: CurrentCoach):
    lvl = ProgressLevel(coach_id=coach.id, **body.model_dump())
    db.add(lvl)
    db.commit()
    return lvl


@router.get("/me/progress-levels", response_model=list[ProgressLevelOut])
def list_levels(db: DB, coach: CurrentCoach):
    return db.scalars(select(ProgressLevel).where(ProgressLevel.coach_id == coach.id)
                      .order_by(ProgressLevel.activity_id, ProgressLevel.rank)).all()


@router.post("/me/progress", response_model=ProgressOut, status_code=201)
def record_progress(body: ProgressIn, db: DB, user: CurrentUser, coach: CurrentCoach):
    enr = db.get(Enrollment, body.enrollment_id)
    if not enr or db.get(Batch, enr.batch_id).coach_id != coach.id:
        raise not_found("Enrollment")
    level = db.get(ProgressLevel, body.level_id) if body.level_id else None
    if body.level_id and (not level or level.coach_id != coach.id):
        raise not_found("Level")
    prev = db.scalars(select(StudentProgress).where(StudentProgress.enrollment_id == enr.id)
                      .order_by(StudentProgress.assessed_on.desc())).first()
    rec = StudentProgress(recorded_by=user.id, **body.model_dump())
    db.add(rec)
    db.flush()
    if level and (not prev or not prev.level or prev.level.rank < level.rank):
        notify(db, guardian_ids(db, enr.child_id), NotificationType.LEVEL_UP, f"New level: {level.name}",
               level.skill, {"enrollment_id": enr.id})
    audit(db, user.id, "student_progress", rec.id, "create", after=body.model_dump(mode="json"))
    db.commit()
    return ProgressOut.model_validate(rec).model_copy(update={"level_name": level.name if level else None})


# ------------------------------------------------------------------ dashboard
@router.get("/me/dashboard")
def coach_dashboard(db: DB, coach: CurrentCoach):
    today = date.today()
    batches = db.scalars(select(Batch).where(Batch.coach_id == coach.id, Batch.is_active.is_(True))).all()
    batch_ids = [b.id for b in batches]
    students = db.scalar(select(func.count(func.distinct(Enrollment.child_id))).where(
        Enrollment.batch_id.in_(batch_ids), Enrollment.status == EnrollmentStatus.ACTIVE)) or 0
    todays = db.scalars(select(ClassSession).where(ClassSession.batch_id.in_(batch_ids),
                                                   ClassSession.session_date == today)).all()
    unmarked = db.scalar(select(func.count(ClassSession.id)).where(
        ClassSession.batch_id.in_(batch_ids), ClassSession.status == SessionStatus.SCHEDULED,
        ClassSession.session_date < today)) or 0
    invoices = db.scalars(select(Invoice).where(Invoice.coach_id == coach.id,
                                                Invoice.status == InvoiceStatus.ISSUED)).all()
    outstanding = sum(invoice_balance_paise(db, i) for i in invoices)
    month_start = today.replace(day=1)
    revenue = db.scalar(select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
        Payment.coach_id == coach.id, Payment.status == PaymentStatus.VERIFIED, Payment.paid_on >= month_start))
    to_verify = db.scalar(select(func.count(Payment.id)).where(
        Payment.coach_id == coach.id, Payment.status == PaymentStatus.REPORTED)) or 0
    trials = db.scalar(select(func.count(Enrollment.id)).where(
        Enrollment.batch_id.in_(batch_ids), Enrollment.status == EnrollmentStatus.TRIAL)) or 0
    return {
        "coach": coach.display_name, "approval_status": coach.approval_status,
        "total_students": students, "active_batches": len(batches),
        "todays_classes": [{"session_id": s.id, "batch_id": s.batch_id, "status": s.status,
                            "start_time": s.start_time.strftime("%H:%M") if s.start_time else None}
                           for s in todays],
        "sessions_needing_attendance": unmarked,
        "payments_to_verify": to_verify,
        "outstanding_dues": to_rupees(outstanding),
        "revenue_this_month": to_rupees(revenue),
        "trial_enrollments": trials,
        **rating_summary(db, coach.id),
    }


@router.get("/me/communities")
def my_communities(db: DB, user: CurrentUser):
    coach = get_coach_profile(db, user)
    if not coach:
        raise forbidden()
    out = []
    for l in coach.communities:
        c = db.get(Community, l.community_id)
        out.append({"community_id": c.id, "name": c.name, "city": c.city, "approval_status": l.approval_status})
    return out


@router.post("/me/communities/{community_id}", status_code=201)
def request_community(community_id: str, db: DB, user: CurrentUser):
    """Coach asks to work in another society; that society's admin approves it."""
    coach = get_coach_profile(db, user)
    comm = db.get(Community, community_id)
    if not comm:
        raise not_found("Society")
    if any(l.community_id == community_id for l in coach.communities):
        raise HTTPException(409, "Already requested or approved")
    coach.communities.append(CoachCommunity(community_id=community_id, approval_status=CoachApproval.PENDING))
    admins = db.scalars(select(UserRole.user_id).where(UserRole.role == Role.COMMUNITY_ADMIN,
                                                       UserRole.community_id == community_id)).all()
    notify(db, admins, NotificationType.ANNOUNCEMENT, f"Coach approval needed: {coach.display_name}",
           f"Wants to run classes in {comm.name}", {"coach_id": coach.id})
    audit(db, user.id, "coach_profile", coach.id, "request_community", after={"community": community_id})
    db.commit()
    return {"community_id": community_id, "name": comm.name, "city": comm.city, "approval_status": "pending"}
