from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.enums import PaymentMethod


class InvoiceIn(BaseModel):
    enrollment_id: str
    description: str
    amount: Decimal | None = Field(default=None, gt=0, description="Defaults to the enrollment's fee plan")
    classes_included: int | None = None
    due_date: date
    period_start: date | None = None
    period_end: date | None = None


class InvoiceOut(BaseModel):
    id: str
    number: str
    enrollment_id: str
    child_id: str
    child_name: str | None = None
    parent_name: str | None = None
    parent_phone: str | None = None
    activity: str | None = None
    coach_id: str
    description: str
    amount: Decimal
    paid: Decimal
    pending_verification: Decimal
    balance: Decimal
    classes_included: int | None
    due_date: date
    status: str  # issued | void
    payment_status: str  # unpaid | partially_paid | paid | void
    is_overdue: bool


class AllocationIn(BaseModel):
    invoice_id: str
    amount: Decimal = Field(gt=0)


class PaymentIn(BaseModel):
    """Manual entry. A parent reports a payment; a coach recording cash is auto-verified."""

    coach_id: str | None = None
    amount: Decimal = Field(gt=0)
    method: PaymentMethod = PaymentMethod.UPI
    reference: str | None = None
    paid_on: date
    allocations: list[AllocationIn] = Field(default_factory=list)
    note: str | None = None
    evidence_id: str | None = None


class VerifyIn(BaseModel):
    approve: bool
    allocations: list[AllocationIn] | None = Field(
        default=None, description="Override the suggested allocations when approving"
    )
    rejection_reason: str | None = None


class AllocationOut(BaseModel):
    invoice_id: str
    invoice_number: str
    description: str
    amount: Decimal


class PaymentOut(BaseModel):
    id: str
    coach_id: str
    payer_id: str | None
    payer_name: str | None = None
    amount: Decimal
    method: str
    reference: str | None
    paid_on: date
    status: str
    receipt_number: str | None
    verified_at: datetime | None
    rejection_reason: str | None
    allocations: list[AllocationOut]
    evidence_ids: list[str]
    note: str | None


class ExtractedPayment(BaseModel):
    amount: Decimal | None = None
    reference: str | None = None
    paid_on: date | None = None
    payee: str | None = None
    payee_vpa: str | None = None
    status_text: str | None = None
    screenshot_indicates_success: bool | None = None
    confidence: dict[str, float] = Field(default_factory=dict)


class InvoiceSuggestion(BaseModel):
    invoice_id: str
    invoice_number: str
    description: str
    child_name: str
    balance: Decimal
    suggested_amount: Decimal
    score: float
    reasons: list[str]


class EvidenceOut(BaseModel):
    evidence_id: str | None = None
    ocr_engine: str | None
    extracted: ExtractedPayment
    warnings: list[str]
    duplicate_of_payment_id: str | None = None
    matched_coach_id: str | None = None
    matched_coach_name: str | None = None
    suggestions: list[InvoiceSuggestion] = Field(default_factory=list)
    payment: PaymentOut | None = None
    disclaimer: str = (
        "Extracted from a screenshot. This does not establish that funds were received; "
        "the coach must confirm the payment."
    )


class ReceiptOut(BaseModel):
    receipt_number: str
    issued_at: datetime
    coach_name: str
    payer_name: str | None
    amount: Decimal
    method: str
    reference: str | None
    paid_on: date
    lines: list[AllocationOut]
