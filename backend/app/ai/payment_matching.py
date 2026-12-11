"""Screenshot -> evidence record -> coach match -> invoice suggestions.

Pipeline:  OCR extracts | rules validate | duplicate detection | suggest dues |
coach confirms. Nothing here marks money as received.
"""

import hashlib
import re
from datetime import date
from decimal import Decimal
from difflib import SequenceMatcher
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.ocr import get_ocr_engine
from app.ai.payment_parser import parse_upi_text
from app.config import get_settings
from app.models import Child, CoachProfile, Invoice, ParentChild, PaymentEvidence, User
from app.models.enums import InvoiceStatus
from app.schemas.billing import EvidenceOut, ExtractedPayment, InvoiceSuggestion
from app.schemas.common import to_paise, to_rupees
from app.services.billing import find_duplicate_reference, invoice_balance_paise

ALLOWED_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def match_coach(db: Session, extracted: ExtractedPayment,
                candidates: list[CoachProfile] | None = None) -> tuple[CoachProfile | None, float]:
    coaches = candidates if candidates is not None else list(db.scalars(select(CoachProfile)))
    best, best_score = None, 0.0
    for c in coaches:
        if extracted.payee_vpa and c.upi_vpa and extracted.payee_vpa.lower() == c.upi_vpa.lower():
            return c, 1.0
        if not extracted.payee:
            continue
        names = [c.display_name] + [n for n in (c.upi_payee_names or "").split(",") if n.strip()]
        payee = _norm(extracted.payee)
        for n in names:
            n = _norm(n)
            score = SequenceMatcher(None, payee, n).ratio()
            if n and (n in payee or payee in n):
                score = max(score, 0.9)
            if score > best_score:
                best, best_score = c, score
    return (best, best_score) if best_score >= 0.6 else (None, best_score)


def suggest_invoices(db: Session, payer: User, amount: Decimal | None, coach: CoachProfile | None,
                     paid_on: date | None = None) -> list[InvoiceSuggestion]:
    child_ids = list(db.scalars(select(ParentChild.child_id).where(ParentChild.parent_id == payer.id)))
    if not child_ids:
        return []
    q = select(Invoice).where(Invoice.child_id.in_(child_ids), Invoice.status == InvoiceStatus.ISSUED)
    if coach:
        q = q.where(Invoice.coach_id == coach.id)
    open_invoices = [(inv, invoice_balance_paise(db, inv)) for inv in db.scalars(q.order_by(Invoice.due_date))]
    open_invoices = [(inv, bal) for inv, bal in open_invoices if bal > 0]
    amount_p = to_paise(amount) if amount is not None else None
    ref_day = paid_on or date.today()

    out, remaining = [], amount_p
    for inv, bal in open_invoices:
        score, reasons = 0.2 if coach else 0.0, ["same coach"] if coach else []
        if amount_p is not None and bal == amount_p:
            score += 0.6
            reasons.append("amount equals outstanding balance")
        elif amount_p is not None and amount_p < bal:
            score += 0.15
            reasons.append("partial payment")
        days = abs((inv.due_date - ref_day).days)
        if days <= 20:
            score += 0.2 * (1 - days / 20)
            reasons.append(f"due {days} day(s) from payment date")
        # Oldest-first allocation of the paid amount.
        if remaining is None:
            alloc = bal
        else:
            alloc = min(bal, remaining)
            remaining -= alloc
        if alloc <= 0 and amount_p is not None:
            continue
        out.append(InvoiceSuggestion(
            invoice_id=inv.id, invoice_number=inv.number, description=inv.description,
            child_name=db.get(Child, inv.child_id).full_name, balance=to_rupees(bal),
            suggested_amount=to_rupees(alloc), score=round(min(score, 1.0), 2), reasons=reasons))
    # Prefer an exact single-invoice match if one exists.
    exact = [s for s in out if "amount equals outstanding balance" in s.reasons]
    if exact:
        best = max(exact, key=lambda s: s.score)
        best.suggested_amount = best.balance
        return [best] + [s.model_copy(update={"suggested_amount": Decimal("0.00")}) for s in out if s is not best]
    return sorted(out, key=lambda s: -s.score)


def analyse_screenshot(db: Session, payer: User, image_bytes: bytes | None, content_type: str | None,
                       ocr_text: str | None, persist: bool) -> tuple[EvidenceOut, PaymentEvidence | None]:
    settings = get_settings()
    warnings: list[str] = []
    engine_name = None
    if ocr_text is None and image_bytes:
        engine = get_ocr_engine()
        engine_name = engine.name
        ocr_text = engine.extract_text(image_bytes)
        if engine.name == "none":
            warnings.append("No OCR engine installed; enter the payment details manually")
    elif ocr_text is not None:
        engine_name = "provided_text"

    extracted, parse_warnings = parse_upi_text(ocr_text or "")
    warnings += parse_warnings if ocr_text else []

    sha = hashlib.sha256(image_bytes).hexdigest() if image_bytes else hashlib.sha256((ocr_text or "").encode()).hexdigest()
    if db.scalar(select(PaymentEvidence.id).where(PaymentEvidence.sha256 == sha)):
        warnings.append("This exact screenshot has been uploaded before")

    coach, _ = match_coach(db, extracted)
    if extracted.payee and not coach:
        warnings.append(f"Payee '{extracted.payee}' does not match any coach on the platform")
    dup = find_duplicate_reference(db, coach.id if coach else None, extracted.reference)
    if dup:
        warnings.append(f"Reference {extracted.reference} is already recorded against another payment")

    suggestions = suggest_invoices(db, payer, extracted.amount, coach, extracted.paid_on)

    evidence = None
    if persist:
        file_path = ""
        if image_bytes:
            ext = ALLOWED_TYPES.get(content_type or "", ".bin")
            settings.screenshots_dir.mkdir(parents=True, exist_ok=True)
            path: Path = settings.screenshots_dir / f"{sha[:24]}{ext}"
            path.write_bytes(image_bytes)
            file_path = str(path.relative_to(settings.storage_dir))
        evidence = PaymentEvidence(
            uploaded_by=payer.id, file_path=file_path, content_type=content_type, sha256=sha,
            ocr_engine=engine_name, ocr_text=ocr_text, extracted=extracted.model_dump(mode="json"),
            warnings=warnings)
        db.add(evidence)
        db.flush()

    return EvidenceOut(
        evidence_id=evidence.id if evidence else None, ocr_engine=engine_name, extracted=extracted,
        warnings=warnings, duplicate_of_payment_id=dup.id if dup else None,
        matched_coach_id=coach.id if coach else None, matched_coach_name=coach.display_name if coach else None,
        suggestions=suggestions,
    ), evidence
