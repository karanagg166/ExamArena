"""Centralized constants for grading, score thresholds, and analytics."""

from app.core.models import StudentExamStatus
from app.grading.crud import GRADABLE_ATTEMPT_STATUSES

PASSING_PERCENTAGE_THRESHOLD: float = 40.0
DISTINCTION_PERCENTAGE_THRESHOLD: float = 80.0

DEFAULT_PAGE_SIZE: int = 50
MAX_PAGE_SIZE: int = 100

# Attempts closed by the student or by the deadline (see app.attempts.completion).
# IN_PROGRESS attempts have no meaningful score yet and never skew analytics.
FINISHED_ATTEMPT_STATUSES: tuple[StudentExamStatus, ...] = GRADABLE_ATTEMPT_STATUSES
