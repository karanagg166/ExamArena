"""Service boundary for AI-assisted subjective grading using Cohere."""

import asyncio
import logging
import math
import re
from typing import Any

from app.ai.clients.cohere_client import (
    CohereAPIError,
    CohereClient,
    CohereConfigurationError,
    CohereRateLimitError,
    CohereTimeoutError,
)
from app.ai.grading.tools import AIGradingValidationError, validate_proposal
from app.ai.guardrails.injection import detect_injection
from app.ai.prompts.grading import (
    SYSTEM_AI_GRADING_PROMPT,
    SYSTEM_AI_MODERATION_PROMPT,
    build_grading_user_prompt,
)
from app.ai.providers.base import ProviderError, ProviderRateLimited
from app.ai.schemas.grading import (
    AIGradingResult,
    GradingConfidence,
    RubricGrade,
)
from app.core.models import QuestionType
from app.questions.rubric import normalize_rubric

logger = logging.getLogger(__name__)

MODERATION_DISAGREEMENT = "The two grading agents disagree on one or more criteria."
# Scorer/moderator disagreement threshold per criterion: the larger of half a mark and 15% of
# the criterion's marks. Calibrated on evals/datasets/grading_calibration.jsonl: a one-mark
# split on a 4-mark criterion (g05) must go to a teacher, while a half-mark split on a
# 5-mark criterion (g09) is ordinary rater noise. The old 0.05 threshold sent every
# half-mark difference between two live model reads to manual review.
DISAGREEMENT_MIN_MARKS = 0.5
DISAGREEMENT_FRACTION = 0.15


def criterion_tolerance(max_marks: float) -> float:
    return max(DISAGREEMENT_MIN_MARKS, DISAGREEMENT_FRACTION * max_marks)
BOUNDARY_MARKUP = re.compile(
    r"</?(?:context|student_answer|question|grading_rubric|reference_answer|teacher_explanation)\b",
    re.IGNORECASE,
)
MAX_CONTEXT_CHARACTERS = 32_000
# Per grading agent; covers gateway fallback across providers.
AGENT_TIMEOUT_SECONDS = 30

__all__ = [
    "AIGradingProviderError",
    "AIGradingService",
    "AIGradingValidationError",
    "GradingContextMissingError",
    "GradingEligibilityError",
    "validate_grading_eligibility",
]


class GradingEligibilityError(ValueError):
    """Raised when AI grading is requested for an ineligible question type (e.g. objective questions)."""

    pass


class GradingContextMissingError(ValueError):
    """Raised when both reference answer and rubric are absent, making reliable AI grading impossible."""

    pass


class AIGradingProviderError(RuntimeError):
    """Raised when Cohere API encounters a connection, rate limit, timeout, or provider failure."""

    pass


def validate_grading_eligibility(question_type: QuestionType | str) -> None:
    """Explicitly verify that the question is subjective.

    AI grading is strictly reserved for SHORT_ANSWER and ESSAY.
    Objective questions (MULTIPLE_CHOICE, MULTIPLE_SELECT, TRUE_FALSE) are rejected.
    """
    qt_str = (
        question_type.value if hasattr(question_type, "value") else str(question_type)
    )
    if qt_str not in (QuestionType.SHORT_ANSWER.value, QuestionType.ESSAY.value):
        raise GradingEligibilityError(
            f"AI grading is only supported for SHORT_ANSWER and ESSAY questions, received: {qt_str}"
        )


class AIGradingService:
    """Encapsulates AI grading prompt construction, Cohere execution, and invariant enforcement."""

    def __init__(self, client: Any | None = None):
        # Any object exposing ``extract_structured_json`` (CohereClient or LLMGateway).
        # Live: the multi-provider gateway (Groq -> Gemini -> Cohere). Offline/stub mode
        # keeps the legacy CohereClient so COHERE_STUB_MODE behaviour is unchanged.
        if client is None:
            from app.ai.providers.factory import get_llm_gateway

            gateway = get_llm_gateway()
            client = (
                gateway
                if gateway.mode == "live"
                else CohereClient(max_retries=0, timeout=AGENT_TIMEOUT_SECONDS)
            )
        self.client = client

    async def grade_subjective_answer(
        self,
        question_text: str,
        question_type: QuestionType | str,
        max_marks: float,
        student_answer: str | None,
        reference_answer: str | None = None,
        grading_rubric: list[dict[str, Any]] | None = None,
        explanation: str | None = None,
        subject: str | None = None,
        exam_title: str | None = None,
    ) -> AIGradingResult:
        """Evaluates a subjective student answer against reference materials and rubrics.

        Enforces all security, context, and mathematical score invariants server-side.
        """
        # 1. Eligibility guard
        validate_grading_eligibility(question_type)
        qt_str = (
            question_type.value
            if hasattr(question_type, "value")
            else str(question_type)
        )

        clean_student_answer = (student_answer or "").strip()
        clean_reference = (reference_answer or "").strip() or None
        has_rubric = bool(grading_rubric and len(grading_rubric) > 0)
        has_reference = clean_reference is not None

        # 2. Context verification (Part 7)
        if not has_rubric and not has_reference:
            raise GradingContextMissingError(
                "Both reference answer and grading rubric are missing. Teacher manual grading required."
            )

        if not math.isfinite(max_marks) or max_marks <= 0:
            raise GradingContextMissingError("Question marks must be positive and finite.")
        try:
            effective_rubric = normalize_rubric(grading_rubric or [])
        except ValueError as exc:
            raise GradingContextMissingError(str(exc)) from exc
        context_warnings: list[str] = []

        if not has_rubric and has_reference:
            context_warnings.append("Grading rubric not provided")
            # Synthesize single rubric criterion encompassing full question marks
            effective_rubric = [
                {
                    "criterion": "Overall Answer Quality and Accuracy",
                    "marks": float(max_marks),
                    "description": "Comprehensive evaluation against reference answer",
                }
            ]
        elif has_rubric and not has_reference:
            context_warnings.append("Reference answer not provided")

        # 3. Validate rubric criterion marks vs question max marks (Part 9)
        rubric_sum = sum(float(c.get("marks", 0.0)) for c in effective_rubric)
        if rubric_sum > max_marks:
            context_warnings.append(
                f"Rubric total marks ({rubric_sum}) exceeds question maximum marks ({max_marks}). Suggested marks will be capped to {max_marks}."
            )

        # 4. Handle empty/whitespace student answer locally without calling Cohere (Part 29)
        if not clean_student_answer:
            breakdown: list[RubricGrade] = []
            for criterion in effective_rubric:
                c_name = criterion.get("criterion", "Criterion")
                c_max = float(criterion.get("marks", 0.0))
                breakdown.append(
                    RubricGrade(
                        criterion=c_name,
                        max_marks=c_max,
                        awarded_marks=0.0,
                        justification="No answer provided.",
                    )
                )
            return AIGradingResult(
                suggested_marks=0.0,
                max_marks=float(max_marks),
                rubric_breakdown=breakdown,
                feedback="No answer provided.",
                confidence=GradingConfidence.HIGH,
                warnings=context_warnings,
            )

        # Teacher and exam identifiers are intentionally excluded from model context.
        if sum(len(part or "") for part in (
            question_text, student_answer, reference_answer, explanation
        )) > MAX_CONTEXT_CHARACTERS:
            raise GradingContextMissingError("Grading context is too long. Grade this answer manually.")

        user_prompt = build_grading_user_prompt(
            question_text=question_text,
            question_type=qt_str,
            max_marks=float(max_marks),
            student_answer=clean_student_answer,
            reference_answer=clean_reference,
            grading_rubric=effective_rubric,
            explanation=explanation,
        )

        trusted_criteria = {item["criterion"]: item["marks"] for item in effective_rubric}
        # Scorer and moderator read the same prompt independently: run them concurrently.
        reads = [
            asyncio.create_task(self._run_agent(SYSTEM_AI_GRADING_PROMPT, user_prompt, trusted_criteria, max_marks)),
            asyncio.create_task(self._run_agent(SYSTEM_AI_MODERATION_PROMPT, user_prompt, trusted_criteria, max_marks)),
        ]
        try:
            result, review = await asyncio.gather(*reads)
        except BaseException:
            # One read failed: stop the other instead of paying for an unused answer.
            for read in reads:
                read.cancel()
            raise

        reviewed_marks = {item.criterion: item.awarded_marks for item in review.rubric_breakdown}
        if any(
            abs(item.awarded_marks - reviewed_marks[item.criterion]) > criterion_tolerance(item.max_marks)
            for item in result.rubric_breakdown
        ):
            result.confidence = GradingConfidence.LOW
            context_warnings.append(MODERATION_DISAGREEMENT)
        else:
            # Within tolerance: report the mean of the two reads (to the nearest quarter mark),
            # which is a lower-variance estimate than either read alone.
            for item in result.rubric_breakdown:
                mean = (item.awarded_marks + reviewed_marks[item.criterion]) / 2
                item.awarded_marks = min(item.max_marks, round(mean * 4) / 4)
            result.suggested_marks = round(sum(item.awarded_marks for item in result.rubric_breakdown), 2)
        if BOUNDARY_MARKUP.search(clean_student_answer):
            result.confidence = GradingConfidence.LOW
            context_warnings.append("The answer contains grading delimiters. Review it manually.")
        elif detect_injection(clean_student_answer, content=True):
            result.confidence = GradingConfidence.LOW
            context_warnings.append(
                "The answer contains instruction-like text aimed at the grader. Review it manually."
            )
        if rubric_sum > max_marks:
            result.confidence = GradingConfidence.LOW
        if result.suggested_marks > max_marks:
            result.suggested_marks = float(max_marks)
            context_warnings.append(
                f"AI suggested marks capped to question maximum marks ({max_marks})."
            )

        confidence_order = (GradingConfidence.LOW, GradingConfidence.MEDIUM, GradingConfidence.HIGH)
        result.confidence = min(result.confidence, review.confidence, key=confidence_order.index)
        if not has_rubric or not has_reference:
            result.confidence = min(result.confidence, GradingConfidence.MEDIUM, key=confidence_order.index)
        result.warnings = list(dict.fromkeys([*context_warnings, *result.warnings]))
        return result

    async def _run_agent(
        self,
        instructions: str,
        prompt: str,
        trusted_criteria: dict[str, float],
        max_marks: float,
    ) -> AIGradingResult:
        try:
            async with asyncio.timeout(AGENT_TIMEOUT_SECONDS):
                raw_json, _ = await self.client.extract_structured_json(
                    messages=[
                        {"role": "system", "content": instructions},
                        {"role": "user", "content": prompt},
                    ],
                    schema=AIGradingResult.model_json_schema(),
                    temperature=0.0,
                )
        except (CohereRateLimitError, ProviderRateLimited) as exc:
            raise AIGradingProviderError("AI grading service rate limit reached.") from exc
        except ProviderError as exc:
            logger.warning("Grading provider failure: %s", type(exc).__name__)
            raise AIGradingProviderError("AI grading service is unavailable.") from exc
        except (CohereConfigurationError, CohereTimeoutError, CohereAPIError, TimeoutError) as exc:
            logger.warning("Grading provider failure: %s", type(exc).__name__)
            raise AIGradingProviderError("AI grading service is unavailable.") from exc
        except Exception as exc:
            logger.error("Unexpected grading provider failure: %s", type(exc).__name__)
            raise AIGradingProviderError("AI grading service is unavailable.") from exc

        return validate_proposal(raw_json, trusted_criteria, max_marks)
