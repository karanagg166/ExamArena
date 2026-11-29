"""Deterministic validation and score calculation for each grading agent."""

from math import fsum

from pydantic import ValidationError

from app.ai.schemas.grading import AIGradingResult


class AIGradingValidationError(ValueError):
    """The model response failed schema or scoring validation."""


def validate_proposal(
    raw_json: str, criteria: dict[str, float], max_marks: float
) -> AIGradingResult:
    if len(raw_json) > 50_000:
        raise AIGradingValidationError("AI grading returned too much data.")
    try:
        result = AIGradingResult.model_validate_json(raw_json, strict=True)
    except ValidationError:
        raise AIGradingValidationError("AI grading returned invalid structured output.") from None

    totals: dict[str, float] = {}
    for item in result.rubric_breakdown:
        name = item.criterion.strip()
        if name in totals:
            raise AIGradingValidationError("Duplicate criterion in AI grading breakdown.")
        if name not in criteria:
            raise AIGradingValidationError("AI grading invented unknown criterion.")
        maximum = criteria[name]
        if abs(item.max_marks - maximum) > 0.05:
            raise AIGradingValidationError("Criterion max marks altered from trusted rubric.")
        if item.awarded_marks - maximum > 0.05:
            raise AIGradingValidationError("Awarded marks exceed criterion maximum.")
        item.criterion = name
        item.max_marks = maximum
        item.awarded_marks = min(item.awarded_marks, maximum)
        totals[name] = item.awarded_marks

    if set(totals) != criteria.keys():
        raise AIGradingValidationError("Missing required rubric criterion.")
    total = round(fsum(totals.values()), 2)
    if abs(total - result.suggested_marks) > 0.05:
        raise AIGradingValidationError("Inconsistent AI scoring: total differs from rubric sum.")

    result.suggested_marks = total
    result.max_marks = max_marks
    return result
