"""PII redaction and reversible pseudonymisation of student identity.

Prompts and logs never need a real student's name, email or phone. Analytics and
proctoring tools replace names with stable aliases (``Student-1``) before data reaches a
model; the service maps aliases back only in the response to an already-authorised user.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("TOKEN", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{8,}=*")),
    ("TOKEN", re.compile(r"(?<![\w-])(?:sk-[\w-]{12,}|gsk_[\w-]{12,}|AIza[\w-]{20,}|eyJ[\w-]+\.[\w-]+\.[\w-]+)")),
    ("EMAIL", re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9-]+(?:\.[A-Z0-9-]+)*\.[A-Z]{2,}\b")),
    ("PHONE", re.compile(r"(?<![\w.])(?:\+?\d{1,3}[ -]?)?(?:\(?\d{3}\)?[ -]?)\d{3}[ -]?\d{4}(?![\w.])")),
    ("ID_NUMBER", re.compile(r"(?<![\w.])\d{11,19}(?![\w.])")),
)


def redact_pii(text: str) -> str:
    value = text or ""
    for kind, pattern in _PATTERNS:
        value = pattern.sub(f"[REDACTED_{kind}]", value)
    return value


def contains_pii(text: str) -> bool:
    return any(pattern.search(text or "") for _, pattern in _PATTERNS)


@dataclass
class Pseudonymizer:
    """Stable per-request alias map: real value -> ``Student-N``."""

    prefix: str = "Student"
    _forward: dict[str, str] = field(default_factory=dict)
    _reverse: dict[str, str] = field(default_factory=dict)

    def alias(self, real: str | None) -> str:
        key = (real or "").strip()
        if not key:
            return f"{self.prefix}-unknown"
        if key not in self._forward:
            alias = f"{self.prefix}-{len(self._forward) + 1}"
            self._forward[key] = alias
            self._reverse[alias] = key
        return self._forward[key]

    def scrub(self, text: str) -> str:
        """Replace any known real value appearing in free text (e.g. a model echo)."""
        value = text or ""
        for real in sorted(self._forward, key=len, reverse=True):
            value = re.sub(re.escape(real), self._forward[real], value, flags=re.I)
        return value

    def restore(self, text: str) -> str:
        value = text or ""
        for alias in sorted(self._reverse, key=len, reverse=True):
            value = re.sub(rf"\b{re.escape(alias)}\b", self._reverse[alias], value)
        return value

    @property
    def size(self) -> int:
        return len(self._forward)
