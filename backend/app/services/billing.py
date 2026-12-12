"""Invoice/payment ledger logic."""

from datetime import date, datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Activity, Batch, Child, CoachProfile, Enrollment, Invoice, ParentChild, Payment, PaymentAllocation, PaymentEvidence,
    User,
)
from app.models.enums import InvoiceStatus, NotificationType, PaymentStatus
from app.schemas.billing import AllocationIn, AllocationOut, InvoiceOut, PaymentOut, ReceiptOut
from app.schemas.common import to_paise, to_rupees
from app.services.common import audit, guardian_ids, next_number, notify


def _allocated(db: Session, invoice_id: str, payment_status: str) -> int:
    return db.scalar(
        select(func.coalesce(func.sum(PaymentAllocation.amount_paise), 0))
        .join(Payment, Payment.id == PaymentAllocation.payment_id)
        .where(PaymentAllocation.invoice_id == invoice_id, Payment.status == payment_status)
    ) or 0


def invoice_balance_paise(db: Session, invoice: Invoice) -> int:
    if invoice.status == InvoiceStatus.VOID:
        return 0
    return invoice.amount_paise - _allocated(db, invoice.id, PaymentStatus.VERIFIED)


def invoice_out(db: Session, inv: Invoice, today: date | None = None) -> InvoiceOut:
    today = today or date.today()
    paid = _allocated(db, inv.id, PaymentStatus.VERIFIED)
    pending = _allocated(db, inv.id, PaymentStatus.REPORTED)
    balance = 0 if inv.status == InvoiceStatus.VOID else max(inv.amount_paise - paid, 0)
    if inv.status == InvoiceStatus.VOID:
        pay_status = "void"
    elif balance == 0:
        pay_status = "paid"
    elif paid > 0:
        pay_status = "partially_paid"
    else:
        pay_status = "unpaid"
    child = db.get(Child, inv.child_id)
    enr = db.get(Enrollment, inv.enrollment_id)
    activity = db.scalar(select(Activity.name).join(Batch, Batch.activity_id == Activity.id)
                         .where(Batch.id == enr.batch_id)) if enr else None
    guardian = db.scalar(select(User).join(ParentChild, ParentChild.parent_id == User.id)
                         .where(ParentChild.child_id == inv.child_id).order_by(ParentChild.is_primary.desc()))
    return InvoiceOut(
        id=inv.id, number=inv.number, enrollment_id=inv.enrollment_id, child_id=inv.child_id,
        child_name=child.full_name if child else None, activity=activity, coach_id=inv.coach_id,
        parent_name=guardian.full_name if guardian else None, parent_phone=guardian.phone if guardian else None,
        description=inv.description, amount=to_rupees(inv.amount_paise), paid=to_rupees(paid),
        pending_verification=to_rupees(pending), balance=to_rupees(balance),
        classes_included=inv.classes_included, due_date=inv.due_date, status=inv.status,
        payment_status=pay_status, is_overdue=balance > 0 and inv.due_date < today,
    )


def payment_out(db: Session, p: Payment) -> PaymentOut:
    allocs = []
    for a in p.allocations:
        inv = db.get(Invoice, a.invoice_id)
        allocs.append(AllocationOut(invoice_id=inv.id, invoice_number=inv.number,
                                    description=inv.description, amount=to_rupees(a.amount_paise)))
    payer = db.get(User, p.payer_id) if p.payer_id else None
    return PaymentOut(
        id=p.id, coach_id=p.coach_id, payer_id=p.payer_id, payer_name=payer.full_name if payer else None, amount=to_rupees(p.amount_paise), method=p.method,
        reference=p.reference, paid_on=p.paid_on, status=p.status, receipt_number=p.receipt_number,
        verified_at=p.verified_at, rejection_reason=p.rejection_reason, allocations=allocs,
        evidence_ids=[e.id for e in p.evidence if e.file_path], note=p.note,
    )


def create_invoice(db: Session, actor: User, coach: CoachProfile, enrollment: Enrollment, description: str,
                   amount_paise: int | None, classes_included: int | None, due_date: date,
                   period_start: date | None = None, period_end: date | None = None) -> Invoice:
    plan = enrollment.fee_plan
    if amount_paise is None:
        if not plan:
            raise HTTPException(422,
                                "No amount given and the enrollment has no fee plan")
        amount_paise = plan.amount_paise
    if classes_included is None and plan and plan.plan_type == "package":
        classes_included = plan.classes_included
    inv = Invoice(
        number=next_number(db, "INV"), enrollment_id=enrollment.id, child_id=enrollment.child_id,
        coach_id=coach.id, fee_plan_id=plan.id if plan else None, description=description,
        amount_paise=amount_paise, classes_included=classes_included, due_date=due_date,
        period_start=period_start, period_end=period_end, issued_by=actor.id,
    )
    db.add(inv)
    db.flush()
    audit(db, actor.id, "invoice", inv.id, "create", after={"amount_paise": amount_paise, "due": str(due_date)})
    notify(db, guardian_ids(db, enrollment.child_id), NotificationType.INVOICE_ISSUED,
           f"New fee: {description}", f"₹{to_rupees(amount_paise)} due on {due_date:%d %b %Y}",
           {"invoice_id": inv.id})
    return inv


def validate_allocations(db: Session, coach_id: str, amount_paise: int, allocations: list[AllocationIn],
                         payer: User | None, exclude_payment_id: str | None = None) -> list[tuple[Invoice, int]]:
    from app.core.permissions import is_guardian  # local import avoids a cycle

    result, total = [], 0
    for a in allocations:
        inv = db.get(Invoice, a.invoice_id)
        if not inv or inv.coach_id != coach_id or inv.status == InvoiceStatus.VOID:
            raise HTTPException(422, f"Invoice {a.invoice_id} is not payable here")
        if payer is not None and not is_guardian(db, payer, inv.child_id):
            raise HTTPException(422, f"Invoice {inv.number} is not for your child")
        amt = to_paise(a.amount)
        if amt > invoice_balance_paise(db, inv):
            raise HTTPException(422,
                                f"Allocation exceeds the outstanding balance on {inv.number}")
        total += amt
        result.append((inv, amt))
    if total > amount_paise:
        raise HTTPException(422, "Allocations exceed the payment amount")
    return result


def find_duplicate_reference(db: Session, coach_id: str | None, reference: str | None,
                             exclude_id: str | None = None) -> Payment | None:
    if not reference:
        return None
    q = select(Payment).where(Payment.reference == reference, Payment.status != PaymentStatus.REJECTED)
    if coach_id:
        q = q.where(Payment.coach_id == coach_id)
    if exclude_id:
        q = q.where(Payment.id != exclude_id)
    return db.scalars(q).first()


def record_payment(db: Session, actor: User, coach: CoachProfile, amount_paise: int, method: str,
                   reference: str | None, paid_on: date, allocations: list[AllocationIn],
                   note: str | None, auto_verify: bool, payer_id: str | None,
                   evidence: PaymentEvidence | None = None) -> Payment:
    reference = reference.strip().upper() if reference else None
    dup = find_duplicate_reference(db, coach.id, reference)
    if dup:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"Transaction reference {reference} was already recorded (payment {dup.id})")
    payer = db.get(User, payer_id) if payer_id and not auto_verify else None
    pairs = validate_allocations(db, coach.id, amount_paise, allocations, payer)
    p = Payment(coach_id=coach.id, payer_id=payer_id, amount_paise=amount_paise, method=method,
                reference=reference, paid_on=paid_on, recorded_by=actor.id, note=note,
                status=PaymentStatus.REPORTED)
    p.allocations = [PaymentAllocation(invoice_id=inv.id, amount_paise=amt) for inv, amt in pairs]
    db.add(p)
    db.flush()
    if evidence:
        evidence.payment_id = p.id
    audit(db, actor.id, "payment", p.id, "report", after={"amount_paise": amount_paise, "reference": reference})
    if auto_verify:
        _mark_verified(db, actor, p)
    else:
        notify(db, [coach.user_id], NotificationType.PAYMENT_REPORTED, "Payment awaiting confirmation",
               f"₹{to_rupees(amount_paise)} reported" + (f" (ref {reference})" if reference else ""),
               {"payment_id": p.id})
    return p


def _payment_guardians(db: Session, p: Payment) -> set[str]:
    ids = {p.payer_id} if p.payer_id else set()
    for a in p.allocations:
        ids.update(guardian_ids(db, db.get(Invoice, a.invoice_id).child_id))
    return ids


def _mark_verified(db: Session, actor: User, p: Payment) -> None:
    p.status = PaymentStatus.VERIFIED
    p.verified_by = actor.id
    p.verified_at = datetime.now(timezone.utc)
    p.receipt_number = next_number(db, "RCPT")
    audit(db, actor.id, "payment", p.id, "verify", after={"receipt": p.receipt_number})
    notify(db, _payment_guardians(db, p), NotificationType.PAYMENT_VERIFIED, "Payment confirmed",
           f"₹{to_rupees(p.amount_paise)} received. Receipt {p.receipt_number}", {"payment_id": p.id})


def verify_payment(db: Session, actor: User, coach: CoachProfile, p: Payment, approve: bool,
                   allocations: list[AllocationIn] | None, rejection_reason: str | None) -> Payment:
    if p.coach_id != coach.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Payment not found")
    if p.status != PaymentStatus.REPORTED:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Payment is already {p.status}")
    if not approve:
        p.status = PaymentStatus.REJECTED
        p.rejection_reason = rejection_reason or "Not received"
        audit(db, actor.id, "payment", p.id, "reject", note=p.rejection_reason)
        notify(db, _payment_guardians(db, p), NotificationType.PAYMENT_REJECTED, "Payment not confirmed",
               p.rejection_reason, {"payment_id": p.id})
        return p
    if allocations is not None:
        before = [(a.invoice_id, a.amount_paise) for a in p.allocations]
        p.allocations.clear()
        db.flush()
        pairs = validate_allocations(db, coach.id, p.amount_paise, allocations, None)
        p.allocations.extend(PaymentAllocation(invoice_id=i.id, amount_paise=amt) for i, amt in pairs)
        audit(db, actor.id, "payment", p.id, "reallocate", before={"allocations": before},
              after={"allocations": [(i.id, amt) for i, amt in pairs]})
    else:
        # Re-check balances: another payment may have settled the invoice meanwhile.
        for a in p.allocations:
            if a.amount_paise > invoice_balance_paise(db, db.get(Invoice, a.invoice_id)):
                raise HTTPException(status.HTTP_409_CONFLICT,
                                    "An allocated invoice no longer has that balance; pass allocations explicitly")
    _mark_verified(db, actor, p)
    return p


def receipt_for(db: Session, p: Payment) -> ReceiptOut:
    if p.status != PaymentStatus.VERIFIED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Receipts exist only for verified payments")
    coach = db.get(CoachProfile, p.coach_id)
    payer = db.get(User, p.payer_id) if p.payer_id else None
    out = payment_out(db, p)
    return ReceiptOut(receipt_number=p.receipt_number, issued_at=p.verified_at, coach_name=coach.display_name,
                      payer_name=payer.full_name if payer else None, amount=out.amount, method=p.method,
                      reference=p.reference, paid_on=p.paid_on, lines=out.allocations)
