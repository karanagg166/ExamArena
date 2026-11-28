"""Agent tools. Each handler enforces the same authorization as the matching REST route."""

from functools import lru_cache

from app.ai.runtime.tools import ToolRegistry
from app.ai.tools.analytics_tools import ANALYTICS_TOOLS
from app.ai.tools.exam_tools import EXAM_TOOLS
from app.ai.tools.review_tools import REVIEW_TOOLS
from app.ai.tools.student_tools import STUDENT_TOOLS


@lru_cache(maxsize=1)
def default_registry() -> ToolRegistry:
    return ToolRegistry([*STUDENT_TOOLS, *ANALYTICS_TOOLS, *EXAM_TOOLS, *REVIEW_TOOLS])


__all__ = ["default_registry"]
