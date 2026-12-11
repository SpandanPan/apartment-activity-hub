"""Import every model here so Base.metadata (and Alembic) sees all tables."""

from app.models.activities import (
    Activity,
    Attendance,
    AttendanceCorrection,
    Batch,
    ClassSession,
    Enrollment,
    FeePlan,
    ProgressLevel,
    StudentProgress,
)
from app.models.billing import AuditLog, Counter, Invoice, Payment, PaymentAllocation, PaymentEvidence
from app.models.comms import Announcement, Notification
from app.models.people import (
    Child,
    CoachCommunity,
    CoachProfile,
    Community,
    CommunityMember,
    Facility,
    ParentChild,
    User,
    UserRole,
)

__all__ = [
    "Activity", "Announcement", "Attendance", "AttendanceCorrection", "AuditLog", "Batch", "Child",
    "ClassSession", "CoachCommunity", "CoachProfile", "Community", "CommunityMember", "Counter",
    "Enrollment", "Facility", "FeePlan", "Invoice", "Notification", "ParentChild", "Payment",
    "PaymentAllocation", "PaymentEvidence", "ProgressLevel", "StudentProgress", "User", "UserRole",
]
