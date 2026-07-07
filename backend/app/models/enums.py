from enum import Enum


class UserRole(str, Enum):
    STUDENT = "student"


class AccountStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class JobSourceType(str, Enum):
    ATS = "ats"
    MANUAL = "manual"


class JobType(str, Enum):
    INTERNSHIP = "internship"
    CAMPUS_FULLTIME = "campus_fulltime"
    FULLTIME = "fulltime"
    OTHER = "other"


class JobStatus(str, Enum):
    RECRUITING = "recruiting"
    CLOSING_SOON = "closing_soon"
    CLOSED = "closed"


class JobQualityStatus(str, Enum):
    NORMAL = "normal"
    INCOMPLETE = "incomplete"


class ResumeSubmissionSourceType(str, Enum):
    PASTED_TEXT = "pasted_text"
    UPLOADED_FILE = "uploaded_file"


class ResumeParseStatus(str, Enum):
    PENDING = "pending"
    PARSED = "parsed"
    FAILED = "failed"
    CONFIRMED = "confirmed"


class RecommendationLevel(str, Enum):
    HIGH_MATCH = "high_match"
    WORTH_TRYING = "worth_trying"
    CAUTIOUS = "cautious"
    NOT_RECOMMENDED = "not_recommended"


class FeedbackAction(str, Enum):
    SAVED = "saved"
    UNSAVED = "unsaved"
    IGNORED = "ignored"
    APPLIED_MARKED = "applied_marked"


class TaskRunStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class TaskTriggerSource(str, Enum):
    API = "api"
    MANUAL = "manual"
