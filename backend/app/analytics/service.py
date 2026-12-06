"""Centralized analytics service.

``AnalyticsService`` is the stable entry point used by the router and the AI
tools. Each report lives in its own module; access rules live in ``access``.
"""

from app.analytics.class_analytics import get_class_analytics
from app.analytics.exam_analytics import get_exam_analytics
from app.analytics.leaderboard import get_class_leaderboard
from app.analytics.overview import get_teacher_overview
from app.analytics.question_analytics import get_exam_question_analytics
from app.analytics.student_results import get_student_results_for_teacher


class AnalyticsService:
    """Authorized analytical summaries and leaderboards."""

    get_teacher_overview = staticmethod(get_teacher_overview)
    get_class_analytics = staticmethod(get_class_analytics)
    get_class_leaderboard = staticmethod(get_class_leaderboard)
    get_student_results_for_teacher = staticmethod(get_student_results_for_teacher)
    get_exam_analytics = staticmethod(get_exam_analytics)
    get_exam_question_analytics = staticmethod(get_exam_question_analytics)
