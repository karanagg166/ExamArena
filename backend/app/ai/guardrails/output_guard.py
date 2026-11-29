"""Last-stage validation of model text before it reaches a user or an audit record.

- Answer-key leakage: any protected string (correct option text, reference answer, rubric
  descriptions of exams the caller may not see solutions for) found verbatim or with high
  word-shingle overlap blocks the answer.
- Internal details (tracebacks, SQL, filesystem paths) are redacted.
- PII is redacted; pseudonym aliases are left for the service to restore.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from app.ai.guardrails.pii import redact_pii

LEAK_REFUSAL = (
    "I can't share that. Answer keys and solutions are only available after your teacher "
    "releases the results."
)
_INTERNAL = re.compile(
    r"Traceback \(most recent call last\):[\s\S]*"
    r"|\b(?:SELECT|INSERT\s+INTO|UPDATE|DELETE\s+FROM)\b[^\n]{0,160}\b(?:FROM|WHERE|SET|VALUES)\b[^\n]*"
    r"|(?:/(?:Users|home|app|var|tmp|etc)/[^\s`'\"]+)",
    re.I,
)
_WORD = re.compile(r"[a-z0-9]+")
MAX_OUTPUT_CHARS = 6000


@dataclass(frozen=True, slots=True)
class OutputDecision:
    text: str
    leaked: bool
    redacted: bool


def _shingles(text: str, size: int = 4) -> set[tuple[str, ...]]:
    words = _WORD.findall(text.lower())
    return {tuple(words[i : i + size]) for i in range(max(0, len(words) - size + 1))}


def leaks_protected(text: str, protected: Iterable[str]) -> bool:
    lowered = (text or "").lower()
    shingles = None
    for secret in protected:
        value = (secret or "").strip().lower()
        if len(value) < 4:
            continue  # "A", "True" etc. are too short to attribute
        if len(_WORD.findall(value)) <= 6:
            if re.search(rf"(?<![a-z0-9]){re.escape(value)}(?![a-z0-9])", lowered):
                return True
            continue
        if value in lowered:
            return True
        secret_shingles = _shingles(value)
        if not secret_shingles:
            continue
        shingles = shingles if shingles is not None else _shingles(lowered)
        if len(secret_shingles & shingles) / len(secret_shingles) >= 0.5:
            return True
    return False


def guard_output(text: str, *, protected: Iterable[str] = ()) -> OutputDecision:
    value = (text or "").strip()
    if leaks_protected(value, protected):
        return OutputDecision(LEAK_REFUSAL, leaked=True, redacted=True)
    cleaned = _INTERNAL.sub("[redacted]", value)
    cleaned = redact_pii(cleaned)
    if len(cleaned) > MAX_OUTPUT_CHARS:
        cleaned = cleaned[:MAX_OUTPUT_CHARS].rstrip() + "…"
    return OutputDecision(
        cleaned or "I could not produce a verified response.",
        leaked=False,
        redacted=cleaned != value,
    )
