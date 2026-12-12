from datetime import datetime

from sqlalchemy import JSON, Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, IdMixin, TimestampMixin


class Announcement(IdMixin, TimestampMixin, Base):
    """Structured coach communication. batch_id null => all of the coach's batches."""

    __tablename__ = "announcements"

    coach_id: Mapped[str] = mapped_column(ForeignKey("coach_profiles.id"), index=True)
    batch_id: Mapped[str | None] = mapped_column(ForeignKey("batches.id"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))


class Notification(IdMixin, TimestampMixin, Base):
    __tablename__ = "notifications"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str | None] = mapped_column(Text)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OutboundMessage(IdMixin, TimestampMixin, Base):
    """WhatsApp/SMS outbox. dedupe_key stops the same reminder going out twice."""

    __tablename__ = "outbound_messages"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    channel: Mapped[str] = mapped_column(String(16), default="whatsapp")
    to_phone: Mapped[str | None] = mapped_column(String(20))
    kind: Mapped[str] = mapped_column(String(32))  # class_today, fee_due, fee_overdue, class_cancelled, announcement
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued, sent, failed, skipped
    provider: Mapped[str | None] = mapped_column(String(16))
    provider_ref: Mapped[str | None] = mapped_column(String(120))
    error: Mapped[str | None] = mapped_column(Text)
    dedupe_key: Mapped[str | None] = mapped_column(String(160), unique=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CoachReview(IdMixin, TimestampMixin, Base):
    """One rating per parent per coach; only parents whose child is or was enrolled can rate."""

    __tablename__ = "coach_reviews"
    __table_args__ = (UniqueConstraint("coach_id", "parent_id"), CheckConstraint("rating BETWEEN 1 AND 5", name="rating_range"))

    coach_id: Mapped[str] = mapped_column(ForeignKey("coach_profiles.id", ondelete="CASCADE"), index=True)
    parent_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    rating: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str | None] = mapped_column(Text)
