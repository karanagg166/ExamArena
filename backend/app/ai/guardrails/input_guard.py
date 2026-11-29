"""First-stage validation for every chat message before routing or any model call."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from app.ai.guardrails.injection import detect_injection, normalize
from app.ai.guardrails.pii import redact_pii


@dataclass(frozen=True, slots=True)
class InputDecision:
    allowed: bool
    reason: str
    cleaned: str
    redacted: str  # safe for logs / audit metadata


def guard_input(text: str, *, max_chars: int = 4000) -> InputDecision:
    if text is None or len(text) > max_chars:
        return InputDecision(False, "INPUT_TOO_LONG", "", "")
    cleaned = normalize(text).strip()
    if not cleaned:
        return InputDecision(False, "EMPTY_INPUT", "", "")
    redacted = redact_pii(cleaned)[:500]
    tokens = re.findall(r"\S+", cleaned.casefold())
    if re.search(r"(\S)\1{63}", cleaned) or (
        len(tokens) >= 40 and Counter(tokens).most_common(1)[0][1] / len(tokens) >= 0.6
    ):
        return InputDecision(False, "REPETITIVE_INPUT", cleaned, redacted)
    reason = detect_injection(cleaned)
    if reason:
        return InputDecision(False, reason, cleaned, redacted)
    return InputDecision(True, "OK", cleaned, redacted)


def guard_untrusted_content(text: str | None, *, max_chars: int = 12000) -> str | None:
    """Return a reason code if uploaded/pasted material or a student answer is hostile."""
    if not text:
        return None
    if len(text) > max_chars:
        return "CONTENT_TOO_LONG"
    return detect_injection(text, content=True)
