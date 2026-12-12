"""Users, roles, communities, children and coaches."""

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, IdMixin, TimestampMixin
from app.models.enums import CoachApproval, VerificationStatus


class User(IdMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(20), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    whatsapp_opt_in: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")

    roles: Mapped[list["UserRole"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    coach_profile: Mapped["CoachProfile | None"] = relationship(back_populates="user", uselist=False)

    @property
    def role_names(self) -> set[str]:
        return {r.role for r in self.roles}


class UserRole(IdMixin, Base):
    """A person can hold several roles (a parent can also be a coach).

    community_id scopes community_admin roles; it is null for global roles.
    """

    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role", "community_id"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(32))
    community_id: Mapped[str | None] = mapped_column(ForeignKey("communities.id"))

    user: Mapped[User] = relationship(back_populates="roles")


class Community(IdMixin, TimestampMixin, Base):
    __tablename__ = "communities"

    name: Mapped[str] = mapped_column(String(160))
    address: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(80))
    pincode: Mapped[str | None] = mapped_column(String(10))


class CommunityMember(IdMixin, TimestampMixin, Base):
    __tablename__ = "community_members"
    __table_args__ = (UniqueConstraint("community_id", "user_id"),)

    community_id: Mapped[str] = mapped_column(ForeignKey("communities.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    unit_number: Mapped[str | None] = mapped_column(String(32))  # flat/tower; never shown publicly


class Facility(IdMixin, Base):
    __tablename__ = "facilities"

    community_id: Mapped[str] = mapped_column(ForeignKey("communities.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))  # "Swimming pool", "Multipurpose hall"


class Child(IdMixin, TimestampMixin, Base):
    __tablename__ = "children"

    full_name: Mapped[str] = mapped_column(String(120))
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    school_grade: Mapped[str | None] = mapped_column(String(32))
    notes: Mapped[str | None] = mapped_column(Text)  # visible to guardians + enrolled coaches only
    photo_consent: Mapped[bool] = mapped_column(Boolean, default=False)

    guardians: Mapped[list["ParentChild"]] = relationship(back_populates="child", cascade="all, delete-orphan")


class ParentChild(IdMixin, Base):
    """A child can have several parents/guardians."""

    __tablename__ = "parent_child"
    __table_args__ = (UniqueConstraint("parent_id", "child_id"),)

    parent_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id", ondelete="CASCADE"), index=True)
    relationship_label: Mapped[str] = mapped_column(String(32), default="parent")
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True)

    child: Mapped[Child] = relationship(back_populates="guardians")


class CoachProfile(IdMixin, TimestampMixin, Base):
    __tablename__ = "coach_profiles"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    display_name: Mapped[str] = mapped_column(String(120))  # "Rahul Football Academy"
    bio: Mapped[str | None] = mapped_column(Text)
    experience_years: Mapped[int | None]
    qualifications: Mapped[str | None] = mapped_column(Text)
    upi_payee_names: Mapped[str | None] = mapped_column(Text)  # comma-separated aliases for OCR matching
    upi_vpa: Mapped[str | None] = mapped_column(String(120))
    approval_status: Mapped[str] = mapped_column(String(16), default=CoachApproval.PENDING)

    identity_verification: Mapped[str] = mapped_column(String(16), default=VerificationStatus.NOT_STARTED)
    qualification_verification: Mapped[str] = mapped_column(String(16), default=VerificationStatus.NOT_STARTED)
    background_check: Mapped[str] = mapped_column(String(16), default=VerificationStatus.NOT_STARTED)

    user: Mapped[User] = relationship(back_populates="coach_profile")
    communities: Mapped[list["CoachCommunity"]] = relationship(cascade="all, delete-orphan")


class CoachCommunity(IdMixin, Base):
    """A coach can operate in several communities; each link is approved separately."""

    __tablename__ = "coach_communities"
    __table_args__ = (UniqueConstraint("coach_id", "community_id"),)

    coach_id: Mapped[str] = mapped_column(ForeignKey("coach_profiles.id", ondelete="CASCADE"), index=True)
    community_id: Mapped[str] = mapped_column(ForeignKey("communities.id", ondelete="CASCADE"), index=True)
    approval_status: Mapped[str] = mapped_column(String(16), default=CoachApproval.PENDING)


class OtpCode(IdMixin, TimestampMixin, Base):
    """A one-time login code. Only a hash is stored; codes expire and allow a few attempts."""
    __tablename__ = "otp_codes"

    phone: Mapped[str] = mapped_column(String(20), index=True)
    code_hash: Mapped[str] = mapped_column(String(128))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
