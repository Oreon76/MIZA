from enum import StrEnum


class BusinessStatus(StrEnum):
    draft = "draft"
    active = "active"
    suspended = "suspended"


class MembershipRole(StrEnum):
    owner = "OWNER"
    master = "MASTER"


class PlatformRole(StrEnum):
    main_developer = "MAIN_DEVELOPER"


class AppointmentStatus(StrEnum):
    confirmed = "CONFIRMED"
    completed = "COMPLETED"
    cancelled_by_client = "CANCELLED_BY_CLIENT"
    cancelled_by_owner = "CANCELLED_BY_OWNER"
    no_show = "NO_SHOW"
    rescheduled = "RESCHEDULED"


class AppointmentSource(StrEnum):
    mini_app = "MINI_APP"
    bot = "BOT"
    owner = "OWNER"


class NotificationStatus(StrEnum):
    pending = "PENDING"
    processing = "PROCESSING"
    sent = "SENT"
    failed = "FAILED"
    cancelled = "CANCELLED"
    dead = "DEAD"
    # Legacy values kept for pre-Foundation rows; new code uses PROCESSING/DEAD.
    sending = "SENDING"
    skipped = "SKIPPED"


class NotificationChannel(StrEnum):
    telegram = "TELEGRAM"


class CampaignStatus(StrEnum):
    draft = "DRAFT"
    scheduled = "SCHEDULED"
    sending = "SENDING"
    sent = "SENT"
    cancelled = "CANCELLED"
    failed = "FAILED"


NOTIFICATION_TYPES = (
    "booking_confirmed_client",
    "booking_created_owner",
    "new_client_owner",
    "reminder_24h_client",
    "reminder_2h_client",
    "booking_cancelled_client",
    "booking_cancelled_owner",
    "booking_rescheduled_client",
    "booking_rescheduled_owner",
    "visit_thanks_client",
    "review_request_client",
    "promo_broadcast_client",
    "schedule_changed_owner",
    "schedule_changed_client",
    "notification_failed_owner",
)

NOTIFICATION_TYPE_SQL = ", ".join(f"'{value}'" for value in NOTIFICATION_TYPES)
