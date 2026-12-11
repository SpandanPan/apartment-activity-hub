from datetime import date

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

from app.core.permissions import DB, CurrentCoach, CurrentUser, forbidden, get_coach_profile, not_found
from app.models import (
    Batch, ClassSession, CoachCommunity, CoachProfile, Community, Enrollment, FeePlan, Invoice, Payment,
    ProgressLevel, StudentProgress, UserRole,
)
from app.models.enums import (
    CoachApproval, EnrollmentStatus, InvoiceStatus, NotificationType, PaymentStatus, Role, SessionStatus,
)
from app.schemas.activities import FeePlanIn, FeePlanOut, ProgressIn, ProgressLevelIn, ProgressLevelOut, ProgressOut
from app.schemas.common import to_paise, to_rupees
from app.schemas.people import CoachProfileIn, CoachProfileOut
from app.services.billing import invoice_balance_paise
from app.services.common import audit, guardian_ids, notify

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
    }


@router.get("/me/communities")
def my_communities(db: DB, user: CurrentUser):
    coach = get_coach_profile(db, user)
    if not coach:
        raise forbidden()
    return [{"community_id": l.community_id, "approval_status": l.approval_status} for l in coach.communities]
