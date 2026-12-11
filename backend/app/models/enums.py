from enum import StrEnum


class Role(StrEnum):
    PARENT = "parent"
    COACH = "coach"
    COMMUNITY_ADMIN = "community_admin"
    PLATFORM_ADMIN = "platform_admin"


class CoachApproval(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class VerificationStatus(StrEnum):
    """Kept separate on purpose: identity != qualification != background check."""

    NOT_STARTED = "not_started"
    PENDING = "pending"
    VERIFIED = "verified"
    FAILED = "failed"


class FeePlanType(StrEnum):
    MONTHLY = "monthly"  # fixed fee per month, classes per schedule
    PACKAGE = "package"  # prepaid N classes
    PER_CLASS = "per_class"


class EnrollmentStatus(StrEnum):
    TRIAL = "trial"
    ACTIVE = "active"
    PAUSED = "paused"
    ENDED = "ended"


class SessionStatus(StrEnum):
    SCHEDULED = "scheduled"
    CONDUCTED = "conducted"
    CANCELLED = "cancelled"


class AttendanceStatus(StrEnum):
    PRESENT = "present"
    ABSENT = "absent"  # counts against a prepaid package
    EXCUSED = "excused"  # informed absence; does not count against the package


class CorrectionStatus(StrEnum):
    OPEN = "open"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class InvoiceStatus(StrEnum):
    ISSUED = "issued"
    VOID = "void"


class PaymentMethod(StrEnum):
    UPI = "upi"
    CASH = "cash"
    BANK_TRANSFER = "bank_transfer"
    OTHER = "other"


class PaymentStatus(StrEnum):
    REPORTED = "reported"  # parent says they paid; not money in the ledger yet
    VERIFIED = "verified"  # coach confirmed receipt
    REJECTED = "rejected"


class NotificationType(StrEnum):
    ANNOUNCEMENT = "announcement"
    CLASS_CANCELLED = "class_cancelled"
    ATTENDANCE_MARKED = "attendance_marked"
    PAYMENT_REPORTED = "payment_reported"
    PAYMENT_VERIFIED = "payment_verified"
    PAYMENT_REJECTED = "payment_rejected"
    INVOICE_ISSUED = "invoice_issued"
    LOW_BALANCE = "low_balance"
    LEVEL_UP = "level_up"
    CORRECTION_REQUEST = "correction_request"
    CORRECTION_RESOLVED = "correction_resolved"
