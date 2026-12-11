"""Billing ledger.

Invoices (what is owed) and payments (money received) are separate entities.
PaymentAllocation links them many-to-many, so one payment can settle several
invoices and one invoice can receive several partial payments. Only VERIFIED
payments count toward an invoice's paid amount. Money is stored in paise.
"""

from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, IdMixin, TimestampMixin
from app.models.enums import InvoiceStatus, PaymentMethod, PaymentStatus


class Invoice(IdMixin, TimestampMixin, Base):
    __tablename__ = "invoices"

    number: Mapped[str] = mapped_column(String(32), unique=True)
    enrollment_id: Mapped[str] = mapped_column(ForeignKey("enrollments.id"), index=True)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"), index=True)
    coach_id: Mapped[str] = mapped_column(ForeignKey("coach_profiles.id"), index=True)
    fee_plan_id: Mapped[str | None] = mapped_column(ForeignKey("fee_plans.id"))
    description: Mapped[str] = mapped_column(String(200))  # "December 2026 fee"
    period_start: Mapped[date | None] = mapped_column(Date)
    period_end: Mapped[date | None] = mapped_column(Date)
    amount_paise: Mapped[int] = mapped_column(Integer)
    classes_included: Mapped[int | None] = mapped_column(Integer)  # credits this invoice buys
    due_date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[str] = mapped_column(String(16), default=InvoiceStatus.ISSUED)
    issued_by: Mapped[str] = mapped_column(ForeignKey("users.id"))

    allocations: Mapped[list["PaymentAllocation"]] = relationship(back_populates="invoice")


class Payment(IdMixin, TimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (UniqueConstraint("coach_id", "reference"),)

    coach_id: Mapped[str] = mapped_column(ForeignKey("coach_profiles.id"), index=True)
    payer_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True)
    amount_paise: Mapped[int] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(16), default=PaymentMethod.UPI)
    reference: Mapped[str | None] = mapped_column(String(64))  # UTR / UPI txn id; unique per coach
    paid_on: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), default=PaymentStatus.REPORTED)
    recorded_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    verified_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    receipt_number: Mapped[str | None] = mapped_column(String(32), unique=True)
    note: Mapped[str | None] = mapped_column(Text)

    allocations: Mapped[list["PaymentAllocation"]] = relationship(
        back_populates="payment", cascade="all, delete-orphan"
    )
    evidence: Mapped[list["PaymentEvidence"]] = relationship(back_populates="payment")


class PaymentAllocation(IdMixin, Base):
    __tablename__ = "payment_allocations"
    __table_args__ = (UniqueConstraint("payment_id", "invoice_id"),)

    payment_id: Mapped[str] = mapped_column(ForeignKey("payments.id", ondelete="CASCADE"), index=True)
    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.id"), index=True)
    amount_paise: Mapped[int] = mapped_column(Integer)

    payment: Mapped[Payment] = relationship(back_populates="allocations")
    invoice: Mapped[Invoice] = relationship(back_populates="allocations")


class PaymentEvidence(IdMixin, TimestampMixin, Base):
    """An uploaded screenshot plus what OCR extracted from it. Evidence, not proof."""

    __tablename__ = "payment_evidence"

    payment_id: Mapped[str | None] = mapped_column(ForeignKey("payments.id"), index=True)
    uploaded_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    file_path: Mapped[str] = mapped_column(String(400))
    content_type: Mapped[str | None] = mapped_column(String(60))
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    ocr_engine: Mapped[str | None] = mapped_column(String(32))
    ocr_text: Mapped[str | None] = mapped_column(Text)
    extracted: Mapped[dict] = mapped_column(JSON, default=dict)
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list)

    payment: Mapped[Payment | None] = relationship(back_populates="evidence")


class Counter(Base):
    """Simple sequence table for human-readable numbers (INV-2026-000123)."""

    __tablename__ = "counters"

    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[int] = mapped_column(Integer, default=0)


class AuditLog(IdMixin, TimestampMixin, Base):
    __tablename__ = "audit_logs"

    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    entity: Mapped[str] = mapped_column(String(40), index=True)
    entity_id: Mapped[str] = mapped_column(String(32), index=True)
    action: Mapped[str] = mapped_column(String(40))
    before: Mapped[dict | None] = mapped_column(JSON)
    after: Mapped[dict | None] = mapped_column(JSON)
    note: Mapped[str | None] = mapped_column(Text)
