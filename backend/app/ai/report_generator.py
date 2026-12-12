"""Monthly child activity report: deterministic facts + optional LLM narrative."""

import calendar
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.llm import rewrite
from app.ai.periods import month_range
from app.models import Activity, Batch, Child, CoachProfile, Enrollment, Invoice, Payment, PaymentAllocation, StudentProgress
from app.models.enums import InvoiceStatus, PaymentStatus
from app.schemas.common import to_rupees
from app.services.attendance import enrollment_stats
from app.services.billing import invoice_out

NARRATIVE_PROMPT = (
    "Rewrite this monthly activity report for a parent in warm, concise English (max 120 words). "
    "Keep every number, date and name exactly as given. Do not add facts, scores or judgements "
    "about the child's ability that are not in the input."
)


def monthly_report(db: Session, child: Child, year: int, month: int, today: date | None = None,
                   use_llm: bool = True) -> dict:
    today = today or date.today()
    start, end = month_range(year, month)
    label = f"{calendar.month_name[month]} {year}"

    activities, totals = [], {"present": 0, "absent": 0, "excused": 0, "conducted": 0, "cancelled": 0}
    rows = db.execute(select(Enrollment, Batch, Activity.name, CoachProfile.display_name)
                      .join(Batch, Batch.id == Enrollment.batch_id).join(Activity, Activity.id == Batch.activity_id)
                      .join(CoachProfile, CoachProfile.id == Batch.coach_id)
                      .where(Enrollment.child_id == child.id, Enrollment.start_date <= end)).all()
    for enr, batch, act, coach in rows:
        s = enrollment_stats(db, enr, start, end, today)
        prog = db.scalars(select(StudentProgress).where(
            StudentProgress.enrollment_id == enr.id, StudentProgress.assessed_on.between(start, end))
            .order_by(StudentProgress.assessed_on)).all()
        latest = db.scalars(select(StudentProgress).where(StudentProgress.enrollment_id == enr.id)
                            .order_by(StudentProgress.assessed_on.desc())).first()
        activities.append({
            "activity": act, "coach": coach, "batch": batch.name,
            "conducted": s.conducted, "attended": s.present, "absent": s.absent, "excused": s.excused,
            "cancelled": s.cancelled, "attendance_pct": s.attendance_pct,
            "remaining": s.remaining, "remaining_basis": s.remaining_basis,
            "skills_achieved": sorted({sk for p in prog for sk in p.skills_achieved}),
            "current_level": latest.level.name if latest and latest.level else None,
            "coach_comment": prog[-1].coach_comment if prog else None,
            "next_assessment": str(latest.next_assessment_on) if latest and latest.next_assessment_on
            and latest.next_assessment_on >= today else None,
        })
        for k, v in (("present", s.present), ("absent", s.absent), ("excused", s.excused),
                     ("conducted", s.conducted), ("cancelled", s.cancelled)):
            totals[k] += v

    paid = db.scalars(select(PaymentAllocation.amount_paise).join(Payment).join(Invoice).where(
        Invoice.child_id == child.id, Payment.status == PaymentStatus.VERIFIED,
        Payment.paid_on.between(start, end))).all()
    dues = [invoice_out(db, i, today) for i in db.scalars(select(Invoice).where(
        Invoice.child_id == child.id, Invoice.status == InvoiceStatus.ISSUED))]
    dues = [d for d in dues if d.balance > 0]
    marked = totals["present"] + totals["absent"] + totals["excused"]
    participation = round(100 * totals["present"] / marked, 1) if marked else None

    first = child.full_name.split()[0]
    parts = [f"{label} for {first}:"]
    for a in activities:
        line = f"{a['activity']} – attended {a['attended']} of {a['conducted']} classes"
        if a["cancelled"]:
            line += f" ({a['cancelled']} cancelled by the coach)"
        if a["skills_achieved"]:
            line += f"; new skills: {', '.join(a['skills_achieved'])}"
        if a["current_level"]:
            line += f"; current level {a['current_level']}"
        if a["next_assessment"]:
            line += f"; next assessment {date.fromisoformat(a['next_assessment']):%d %b}".replace(" 0", " ")
        parts.append(line + ".")
    if participation is not None:
        parts.append(f"Overall participation {participation:g}%.")
    if dues:
        parts.append(f"Outstanding fees: ₹{sum(d.balance for d in dues):,.0f}.")
    template = " ".join(parts) if activities else f"No activity recorded for {first} in {label}."
    narrative = (rewrite(NARRATIVE_PROMPT, template) if use_llm else None) or template

    return {
        "child_id": child.id, "child": child.full_name, "month": label,
        "activities": activities,
        "totals": {**totals, "missed": totals["absent"] + totals["excused"], "participation_pct": participation},
        "paid_this_month": float(to_rupees(sum(paid))),
        "outstanding": [{"invoice": d.number, "description": d.description, "balance": float(d.balance),
                         "due_date": str(d.due_date)} for d in dues],
        "upcoming_assessments": [{"activity": a["activity"], "date": a["next_assessment"]}
                                 for a in activities if a["next_assessment"]
                                 and date.fromisoformat(a["next_assessment"]) <= today + timedelta(days=45)],
        "narrative": narrative,
        "generated_on": str(today),
    }
