from datetime import date, datetime, time
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.enums import AttendanceStatus, EnrollmentStatus, FeePlanType
from app.schemas.common import ORM


class ActivityIn(BaseModel):
    name: str
    category: str = "sports"


class ActivityOut(ORM, ActivityIn):
    id: str


class FeePlanIn(BaseModel):
    name: str
    plan_type: FeePlanType = FeePlanType.MONTHLY
    amount: Decimal = Field(gt=0)
    classes_included: int | None = Field(default=None, ge=1)
    validity_days: int | None = None


class FeePlanOut(BaseModel):
    id: str
    name: str
    plan_type: str
    amount: Decimal
    classes_included: int | None
    validity_days: int | None
    is_active: bool


class BatchIn(BaseModel):
    name: str
    activity_id: str | None = None
    activity_name: str | None = Field(default=None, description="Used when activity_id is not given; created if new")
    community_id: str
    default_fee_plan_id: str | None = None
    facility_id: str | None = None
    level: str | None = None
    min_age: int | None = None
    max_age: int | None = None
    capacity: int | None = Field(default=None, ge=1)
    days_of_week: list[int] = Field(default_factory=list, description="0=Mon ... 6=Sun")
    start_time: time | None = None
    end_time: time | None = None
    venue: str | None = None


class BatchOut(ORM):
    id: str
    coach_id: str
    community_id: str
    activity_id: str
    name: str
    level: str | None
    min_age: int | None
    max_age: int | None
    capacity: int | None
    days_of_week: list[int]
    start_time: time | None
    end_time: time | None
    venue: str | None
    default_fee_plan_id: str | None
    is_active: bool
    enrolled_count: int = 0


class EnrollmentIn(BaseModel):
    child_id: str
    fee_plan_id: str | None = None
    start_date: date | None = None
    status: EnrollmentStatus = EnrollmentStatus.ACTIVE


class EnrollmentOut(ORM):
    id: str
    child_id: str
    batch_id: str
    fee_plan_id: str | None
    status: str
    start_date: date
    end_date: date | None


class SessionIn(BaseModel):
    batch_id: str
    session_date: date
    start_time: time | None = None
    end_time: time | None = None
    topic: str | None = None
    is_makeup: bool = False
    makeup_for_id: str | None = None


class GenerateSessionsIn(BaseModel):
    batch_id: str
    from_date: date
    to_date: date


class SessionUpdate(BaseModel):
    session_date: date | None = None
    start_time: time | None = None
    end_time: time | None = None
    topic: str | None = None
    notes: str | None = None
    cancel: bool = False
    cancellation_reason: str | None = None


class SessionOut(ORM):
    id: str
    batch_id: str
    session_date: date
    start_time: time | None
    end_time: time | None
    status: str
    cancellation_reason: str | None
    is_makeup: bool
    topic: str | None


class AttendanceMark(BaseModel):
    enrollment_id: str
    status: AttendanceStatus
    remark: str | None = None


class AttendanceIn(BaseModel):
    records: list[AttendanceMark] = Field(default_factory=list)
    default_status: AttendanceStatus | None = Field(
        default=None, description="Apply to every enrolled student not in records (e.g. 'present')"
    )


class AttendanceOut(ORM):
    id: str
    session_id: str
    enrollment_id: str
    status: str
    remark: str | None
    marked_at: datetime


class CorrectionIn(BaseModel):
    requested_status: AttendanceStatus
    reason: str = Field(min_length=3)


class CorrectionResolveIn(BaseModel):
    accept: bool
    note: str | None = None


class CorrectionOut(ORM):
    id: str
    attendance_id: str
    requested_status: str
    reason: str
    status: str
    resolution_note: str | None


class ProgressLevelIn(BaseModel):
    activity_id: str
    rank: int
    name: str
    skill: str | None = None


class ProgressLevelOut(ORM, ProgressLevelIn):
    id: str


class ProgressIn(BaseModel):
    enrollment_id: str
    level_id: str | None = None
    assessed_on: date
    score: int | None = Field(default=None, ge=0, le=100)
    skills_achieved: list[str] = Field(default_factory=list)
    skills_pending: list[str] = Field(default_factory=list)
    coach_comment: str | None = None
    next_assessment_on: date | None = None


class ProgressOut(ORM):
    id: str
    enrollment_id: str
    level_id: str | None
    level_name: str | None = None
    activity: str | None = None
    assessed_on: date
    score: int | None
    skills_achieved: list[str]
    skills_pending: list[str]
    coach_comment: str | None
    next_assessment_on: date | None


class JoinIn(BaseModel):
    child_id: str
    note: str | None = None


class AddStudentIn(BaseModel):
    """Coach adds a student they already teach (e.g. moving off WhatsApp)."""

    child_name: str = Field(min_length=1, max_length=120)
    date_of_birth: date | None = None
    parent_name: str = Field(min_length=1, max_length=120)
    parent_email: str | None = None
    parent_phone: str | None = None
    status: EnrollmentStatus = EnrollmentStatus.ACTIVE
    fee_plan_id: str | None = None


class AddStudentOut(BaseModel):
    enrollment_id: str
    child_id: str
    parent_id: str
    parent_invited: bool
    message: str


class DiscoverOut(BaseModel):
    id: str
    name: str
    activity: str
    category: str
    coach: str
    coach_id: str
    coach_phone: str | None = None
    coach_rating: float | None = None
    coach_rating_count: int = 0
    community: str
    level: str | None
    min_age: int | None
    max_age: int | None
    days_of_week: list[int]
    start_time: time | None
    end_time: time | None
    venue: str | None
    fee: Decimal | None
    fee_type: str | None
    classes_included: int | None
    seats_left: int | None
    enrolled_children: list[dict]
