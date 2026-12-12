import json

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import or_, select

from app.ai.payment_matching import ALLOWED_TYPES, analyse_screenshot
from app.config import get_settings
from app.core.permissions import (
    DB, CurrentCoach, CurrentUser, child_ids_for_parent, get_coach_profile, is_guardian, not_found,
)
from app.models import CoachProfile, Enrollment, Invoice, Payment, PaymentAllocation, PaymentEvidence
from app.models.enums import InvoiceStatus, PaymentMethod, PaymentStatus
from app.schemas.billing import (
    AllocationIn, EvidenceOut, InvoiceIn, InvoiceOut, PaymentIn, PaymentOut, ReceiptOut, VerifyIn,
)
from app.schemas.common import to_paise
from app.services import billing
from app.services.common import audit

router = APIRouter(tags=["payments"])


# ------------------------------------------------------------------- invoices
@router.post("/invoices", response_model=InvoiceOut, status_code=201)
def create_invoice(body: InvoiceIn, db: DB, user: CurrentUser, coach: CurrentCoach):
    enr = db.get(Enrollment, body.enrollment_id)
    if not enr or enr.batch.coach_id != coach.id:
        raise not_found("Enrollment")
    inv = billing.create_invoice(db, user, coach, enr, body.description,
                                 to_paise(body.amount) if body.amount else None, body.classes_included,
                                 body.due_date, body.period_start, body.period_end)
    db.commit()
    return billing.invoice_out(db, inv)


@router.get("/invoices", response_model=list[InvoiceOut])
def list_invoices(db: DB, user: CurrentUser, child_id: str | None = None, open_only: bool = False):
    coach_id = db.scalar(select(CoachProfile.id).where(CoachProfile.user_id == user.id))
    child_ids = child_ids_for_parent(db, user)
    conds = ([Invoice.coach_id == coach_id] if coach_id else []) + ([Invoice.child_id.in_(child_ids)] if child_ids else [])
    if not conds:
        return []
    q = select(Invoice).where(or_(*conds))
    if child_id:
        q = q.where(Invoice.child_id == child_id)
    outs = [billing.invoice_out(db, i) for i in db.scalars(q.order_by(Invoice.due_date.desc()))]
    return [o for o in outs if o.balance > 0] if open_only else outs


@router.post("/invoices/{invoice_id}/void", response_model=InvoiceOut)
def void_invoice(invoice_id: str, reason: str, db: DB, user: CurrentUser, coach: CurrentCoach):
    inv = db.get(Invoice, invoice_id)
    if not inv or inv.coach_id != coach.id:
        raise not_found("Invoice")
    if any(a.payment.status != PaymentStatus.REJECTED for a in inv.allocations):
        raise HTTPException(409, "Invoice has payments against it; refund or reallocate first")
    inv.status = InvoiceStatus.VOID
    audit(db, user.id, "invoice", inv.id, "void", note=reason)
    db.commit()
    return billing.invoice_out(db, inv)


# ------------------------------------------------------------------- payments
def _resolve_coach_for_parent(db, body_coach_id: str | None, allocations: list[AllocationIn]) -> CoachProfile:
    coach_id = body_coach_id
    if not coach_id and allocations:
        inv = db.get(Invoice, allocations[0].invoice_id)
        coach_id = inv.coach_id if inv else None
    coach = db.get(CoachProfile, coach_id) if coach_id else None
    if not coach:
        raise HTTPException(422, "coach_id or an invoice allocation is required")
    return coach


@router.post("/payments", response_model=PaymentOut, status_code=201)
def create_payment(body: PaymentIn, db: DB, user: CurrentUser):
    """Parents report a payment (status=reported). A coach recording a payment
    they received themselves (cash, or a UPI they can see) is verified immediately."""
    own_coach = db.scalar(select(CoachProfile).where(CoachProfile.user_id == user.id))
    is_coach_entry = own_coach is not None and (body.coach_id in (None, own_coach.id)) and not any(
        is_guardian(db, user, db.get(Invoice, a.invoice_id).child_id) for a in body.allocations
        if db.get(Invoice, a.invoice_id))
    if is_coach_entry:
        coach, payer_id = own_coach, None
    else:
        coach, payer_id = _resolve_coach_for_parent(db, body.coach_id, body.allocations), user.id
    evidence = None
    if body.evidence_id:
        evidence = db.get(PaymentEvidence, body.evidence_id)
        if not evidence or evidence.uploaded_by != user.id or evidence.payment_id:
            raise not_found("Evidence")
    p = billing.record_payment(db, user, coach, to_paise(body.amount), body.method, body.reference, body.paid_on,
                               body.allocations, body.note, auto_verify=is_coach_entry, payer_id=payer_id,
                               evidence=evidence)
    db.commit()
    return billing.payment_out(db, p)


@router.post("/payments/evidence", response_model=EvidenceOut, status_code=201)
async def upload_evidence(
    db: DB, user: CurrentUser,
    file: UploadFile | None = File(default=None, description="UPI screenshot (png/jpg/webp)"),
    ocr_text: str | None = Form(default=None, description="Skip OCR and parse this text (dev/testing)"),
    create_payment: bool = Form(default=True, description="Create a 'reported' payment if extraction is usable"),
    allocations: str | None = Form(default=None, description='JSON list: [{"invoice_id": "...", "amount": 2000}]'),
):
    """Parent uploads a screenshot -> OCR -> duplicate checks -> suggested dues ->
    a REPORTED payment the coach must verify. Never marks money as received."""
    data, ctype = None, None
    if file is not None:
        ctype = file.content_type
        if ctype not in ALLOWED_TYPES:
            raise HTTPException(415, "Upload a PNG, JPEG or WEBP screenshot")
        data = await file.read()
        if len(data) > get_settings().max_upload_mb * 1024 * 1024:
            raise HTTPException(413, "File too large")
    elif not ocr_text:
        raise HTTPException(422, "Send a file or ocr_text")
    try:
        allocs = TypeAdapter(list[AllocationIn]).validate_python(json.loads(allocations)) if allocations else None
    except (ValueError, ValidationError) as exc:
        raise HTTPException(422, f"Bad allocations: {exc}") from exc

    result, evidence = analyse_screenshot(db, user, data, ctype, ocr_text, persist=True)
    ex = result.extracted
    usable = (ex.amount is not None and result.matched_coach_id and ex.screenshot_indicates_success is not False
              and not result.duplicate_of_payment_id)
    if create_payment and usable:
        coach = db.get(CoachProfile, result.matched_coach_id)
        if allocs is None:
            allocs = [AllocationIn(invoice_id=s.invoice_id, amount=s.suggested_amount)
                      for s in result.suggestions if s.suggested_amount > 0]
        p = billing.record_payment(db, user, coach, to_paise(ex.amount), PaymentMethod.UPI, ex.reference,
                                   ex.paid_on or evidence.created_at.date(), allocs,
                                   "Created from screenshot", auto_verify=False, payer_id=user.id,
                                   evidence=evidence)
        result.payment = billing.payment_out(db, p)
    elif create_payment:
        result.warnings.append("Payment not created automatically; review the fields and submit POST /payments "
                               "with evidence_id")
    db.commit()
    return result


@router.get("/payments", response_model=list[PaymentOut])
def list_payments(db: DB, user: CurrentUser, status: PaymentStatus | None = None):
    coach_id = db.scalar(select(CoachProfile.id).where(CoachProfile.user_id == user.id))
    child_ids = child_ids_for_parent(db, user)
    conds = [Payment.payer_id == user.id]
    if coach_id:
        conds.append(Payment.coach_id == coach_id)
    if child_ids:
        conds.append(Payment.id.in_(select(PaymentAllocation.payment_id).join(Invoice)
                                    .where(Invoice.child_id.in_(child_ids))))
    q = select(Payment).where(or_(*conds))
    if status:
        q = q.where(Payment.status == status)
    return [billing.payment_out(db, p) for p in db.scalars(q.order_by(Payment.paid_on.desc()).limit(500))]


def _visible_payment(db, user, payment_id: str) -> Payment:
    p = db.get(Payment, payment_id)
    if not p:
        raise not_found("Payment")
    coach = db.get(CoachProfile, p.coach_id)
    if p.payer_id == user.id or coach.user_id == user.id or any(
            is_guardian(db, user, a.invoice.child_id) for a in p.allocations):
        return p
    raise not_found("Payment")


@router.get("/payments/{payment_id}", response_model=PaymentOut)
def get_payment(payment_id: str, db: DB, user: CurrentUser):
    return billing.payment_out(db, _visible_payment(db, user, payment_id))


@router.post("/payments/{payment_id}/verify", response_model=PaymentOut)
def verify_payment(payment_id: str, body: VerifyIn, db: DB, user: CurrentUser, coach: CurrentCoach):
    p = db.get(Payment, payment_id)
    if not p:
        raise not_found("Payment")
    billing.verify_payment(db, user, coach, p, body.approve, body.allocations, body.rejection_reason)
    db.commit()
    return billing.payment_out(db, p)


@router.get("/payments/{payment_id}/receipt", response_model=ReceiptOut)
def receipt(payment_id: str, db: DB, user: CurrentUser):
    return billing.receipt_for(db, _visible_payment(db, user, payment_id))


@router.get("/payments/evidence/{evidence_id}/file")
def evidence_file(evidence_id: str, db: DB, user: CurrentUser):
    ev = db.get(PaymentEvidence, evidence_id)
    if not ev or not ev.file_path:
        raise not_found("Evidence")
    allowed = ev.uploaded_by == user.id
    if not allowed and ev.payment_id:
        coach = get_coach_profile(db, user) if db.scalar(
            select(CoachProfile.id).where(CoachProfile.user_id == user.id)) else None
        allowed = coach is not None and ev.payment.coach_id == coach.id
    if not allowed:
        raise not_found("Evidence")
    return FileResponse(get_settings().storage_dir / ev.file_path, media_type=ev.content_type)


@router.get("/invoices/{invoice_id}/pay")
def upi_pay(invoice_id: str, db: DB, user: CurrentUser):
    """UPI deep link (opens GPay/PhonePe/Paytm with amount filled in) plus a QR for desktop."""
    import urllib.parse  # noqa: PLC0415

    import segno  # noqa: PLC0415

    inv = db.get(Invoice, invoice_id)
    if not inv or not (is_guardian(db, user, inv.child_id) or
                       db.get(CoachProfile, inv.coach_id).user_id == user.id):
        raise not_found("Invoice")
    coach = db.get(CoachProfile, inv.coach_id)
    if not coach.upi_vpa:
        raise HTTPException(409, f"{coach.display_name} hasn't added a UPI ID yet. Pay as usual and upload the screenshot.")
    out = billing.invoice_out(db, inv)
    if out.balance <= 0:
        raise HTTPException(409, "Nothing left to pay on this fee")
    child = out.child_name.split()[0] if out.child_name else ""
    params = {"pa": coach.upi_vpa, "pn": coach.display_name, "am": f"{out.balance:.2f}", "cu": "INR",
              "tn": f"{child} {out.description}"[:50]}
    url = "upi://pay?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    qr = segno.make(url, error="m").svg_inline(scale=5, dark="#142019", light="#ffffff", border=2)
    return {"upi_url": url, "qr_svg": qr, "payee": coach.display_name, "vpa": coach.upi_vpa,
            "amount": out.balance, "note": params["tn"]}
