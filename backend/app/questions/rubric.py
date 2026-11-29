"""Shared rubric validation at grading and authoring boundaries."""

from decimal import Decimal

from pydantic import BaseModel, Field, ValidationError


class RubricCriterion(BaseModel):
    criterion: str = Field(min_length=1, max_length=200)
    marks: float = Field(gt=0, allow_inf_nan=False, strict=True)
    description: str | None = Field(default=None, max_length=1000)


def normalize_rubric(items: list[dict], question_marks: int | None = None) -> list[dict]:
    if len(items) > 12:
        raise ValueError("A rubric may contain up to 12 criteria.")
    normalized: list[dict] = []
    names: set[str] = set()
    total = Decimal(0)
    for item in items:
        try:
            criterion = RubricCriterion.model_validate(item)
        except ValidationError:
            raise ValueError("Each rubric criterion needs a name and positive marks.") from None
        name = criterion.criterion.strip()
        if not name or name.casefold() in names:
            raise ValueError("Rubric criteria must have distinct, non-empty names.")
        marks = Decimal(str(criterion.marks))
        if question_marks is not None and marks.as_tuple().exponent < -2:
            raise ValueError("Rubric marks may have up to two decimal places.")
        total += marks
        names.add(name.casefold())
        normalized.append({
            "criterion": name,
            "marks": criterion.marks,
            "description": (criterion.description or "").strip(),
        })
    if question_marks is not None and items and total != question_marks:
        raise ValueError("Rubric marks must add up to the question marks.")
    return normalized
