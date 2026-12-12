"""Activities, batches, enrollments, class sessions, attendance and progress."""

from datetime import date, datetime, time

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, Time, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, IdMixin, TimestampMixin
from app.models.enums import CorrectionStatus, EnrollmentStatus, FeePlanType, SessionStatus


class Activity(IdMixin, TimestampMixin, Base):
    __tablename__ = "activities"

    name: Mapped[str] = mapped_column(String(80), unique=True)  # Swimming, Football, Dance
    category: Mapped[str] = mapped_column(String(40), default="sports")  # sports, arts, music, language


class FeePlan(IdMixin, TimestampMixin, Base):
    __tablename__ = "fee_plans"

    coach_id: Mapped[str] = mapped_column(ForeignKey("coach_profiles.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    plan_type: Mapped[str] = mapped_column(String(16), default=FeePlanType.MONTHLY)
    amount_paise: Mapped[int] = mapped_column(Integer)
    classes_included: Mapped[int | None] = mapped_column(Integer)  # for packages / monthly caps
    validity_days: Mapped[int | None] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Batch(IdMixin, TimestampMixin, Base):
    __tablename__ = "batches"

    coach_id: Mapped[str] = mapped_column(ForeignKey("coach_profiles.id"), index=True)
    community_id: Mapped[str] = mapped_column(ForeignKey("communities.id"), index=True)
    activity_id: Mapped[str] = mapped_column(ForeignKey("activities.id"), index=True)
    default_fee_plan_id: Mapped[str | None] = mapped_column(ForeignKey("fee_plans.id"))
    facility_id: Mapped[str | None] = mapped_column(ForeignKey("facilities.id"))

    name: Mapped[str] = mapped_column(String(120))
    level: Mapped[str | None] = mapped_column(String(40))
    min_age: Mapped[int | None] = mapped_column(Integer)
    max_age: Mapped[int | None] = mapped_column(Integer)
    capacity: Mapped[int | None] = mapped_column(Integer)
    days_of_week: Mapped[list[int]] = mapped_column(JSON, default=list)  # 0=Mon..6=Sun
    start_time: Mapped[time | None] = mapped_column(Time)
    end_time: Mapped[time | None] = mapped_column(Time)
    venue: Mapped[str | None] = mapped_column(String(120))
    invite_code: Mapped[str | None] = mapped_column(String(16), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    activity: Mapped[Activity] = relationship()
    enrollments: Mapped[list["Enrollment"]] = relationship(back_populates="batch")


class Enrollment(IdMixin, TimestampMixin, Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("child_id", "batch_id"),)

    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"), index=True)
    batch_id: Mapped[str] = mapped_column(ForeignKey("batches.id"), index=True)
    fee_plan_id: Mapped[str | None] = mapped_column(ForeignKey("fee_plans.id"))
    status: Mapped[str] = mapped_column(String(16), default=EnrollmentStatus.ACTIVE)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)

    batch: Mapped[Batch] = relationship(back_populates="enrollments")
    fee_plan: Mapped[FeePlan | None] = relationship()


class ClassSession(IdMixin, TimestampMixin, Base):
    """One actual class. Scheduled != conducted; cancelled sessions never consume credits."""

    __tablename__ = "class_sessions"

    batch_id: Mapped[str] = mapped_column(ForeignKey("batches.id"), index=True)
    session_date: Mapped[date] = mapped_column(Date, index=True)
    start_time: Mapped[time | None] = mapped_column(Time)
    end_time: Mapped[time | None] = mapped_column(Time)
    status: Mapped[str] = mapped_column(String(16), default=SessionStatus.SCHEDULED)
    cancellation_reason: Mapped[str | None] = mapped_column(Text)
    is_makeup: Mapped[bool] = mapped_column(Boolean, default=False)
    makeup_for_id: Mapped[str | None] = mapped_column(ForeignKey("class_sessions.id"))
    topic: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)

    batch: Mapped[Batch] = relationship()
    attendance: Mapped[list["Attendance"]] = relationship(back_populates="session")


class Attendance(IdMixin, TimestampMixin, Base):
    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("session_id", "enrollment_id"),)

    session_id: Mapped[str] = mapped_column(ForeignKey("class_sessions.id", ondelete="CASCADE"), index=True)
    enrollment_id: Mapped[str] = mapped_column(ForeignKey("enrollments.id"), index=True)
    status: Mapped[str] = mapped_column(String(16))
    marked_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    marked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    remark: Mapped[str | None] = mapped_column(String(200))

    session: Mapped[ClassSession] = relationship(back_populates="attendance")
    enrollment: Mapped[Enrollment] = relationship()


class AttendanceCorrection(IdMixin, TimestampMixin, Base):
    """Parent flags an attendance record they believe is wrong; coach resolves it."""

    __tablename__ = "attendance_corrections"

    attendance_id: Mapped[str] = mapped_column(ForeignKey("attendance.id", ondelete="CASCADE"), index=True)
    requested_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    requested_status: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default=CorrectionStatus.OPEN)
    resolved_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    resolution_note: Mapped[str | None] = mapped_column(Text)


class ProgressLevel(IdMixin, Base):
    """Coach-defined ladder for an activity, e.g. Swimming: Beginner -> Level 1 -> ..."""

    __tablename__ = "progress_levels"
    __table_args__ = (UniqueConstraint("coach_id", "activity_id", "rank"),)

    coach_id: Mapped[str] = mapped_column(ForeignKey("coach_profiles.id", ondelete="CASCADE"), index=True)
    activity_id: Mapped[str] = mapped_column(ForeignKey("activities.id"))
    rank: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(60))
    skill: Mapped[str | None] = mapped_column(String(200))


class StudentProgress(IdMixin, TimestampMixin, Base):
    __tablename__ = "student_progress"

    enrollment_id: Mapped[str] = mapped_column(ForeignKey("enrollments.id", ondelete="CASCADE"), index=True)
    level_id: Mapped[str | None] = mapped_column(ForeignKey("progress_levels.id"))
    assessed_on: Mapped[date] = mapped_column(Date)
    score: Mapped[int | None] = mapped_column(Integer)
    skills_achieved: Mapped[list[str]] = mapped_column(JSON, default=list)
    skills_pending: Mapped[list[str]] = mapped_column(JSON, default=list)
    coach_comment: Mapped[str | None] = mapped_column(Text)
    next_assessment_on: Mapped[date | None] = mapped_column(Date)
    recorded_by: Mapped[str] = mapped_column(ForeignKey("users.id"))

    level: Mapped[ProgressLevel | None] = relationship()
