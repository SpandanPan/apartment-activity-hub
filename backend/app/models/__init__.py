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
from app.models.comms import Announcement, CoachReview, Notification, OutboundMessage
from app.models.people import (
    Child,
    CoachCommunity,
    CoachProfile,
    Community,
    CommunityMember,
    Facility,
    OtpCode,
    ParentChild,
    User,
    UserRole,
)

__all__ = [
    "Activity", "Announcement", "Attendance", "AttendanceCorrection", "AuditLog", "Batch", "Child",
    "ClassSession", "CoachCommunity", "CoachReview", "CoachProfile", "Community", "CommunityMember", "Counter",
    "Enrollment", "Facility", "OtpCode", "FeePlan", "Invoice", "Notification", "OutboundMessage", "ParentChild", "Payment",
    "PaymentAllocation", "PaymentEvidence", "ProgressLevel", "StudentProgress", "User", "UserRole",
]
