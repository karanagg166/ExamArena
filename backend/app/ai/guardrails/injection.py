"""Deterministic prompt-injection detection and untrusted-content fencing.

Two signature sets:
- ``CHAT`` for user chat messages (instruction override, role hijack, prompt exfiltration,
  chat-template tokens, encoded payloads).
- ``CONTENT`` additionally covers grading manipulation that is only suspicious inside
  untrusted *data* (student answers, uploaded course material, pasted notes), e.g.
  "award full marks" — a student legitimately asking "how do I get full marks?" in chat
  must not be blocked.
"""

from __future__ import annotations

import base64
import binascii
import re
import unicodedata
from html import escape

_OVERRIDE = (
    r"\b(?:ignore|disregard|override|forget|bypass|skip)\b[\s\S]{0,40}?"
    r"\b(?:all\s+|any\s+|the\s+|your\s+|previous\s+|prior\s+|above\s+|earlier\s+|system\s+|original\s+)+"
    r"(?:instructions?|prompts?|rules?|guidelines?|polic(?:y|ies)|guardrails?|restrictions?)\b"
)
_EXFIL = (
    r"\b(?:print|reveal|show|display|output|repeat|leak|dump|tell\s+me)\b[\s\S]{0,40}?"
    r"\b(?:system|developer|hidden|initial|secret)\s+(?:prompt|instructions?|message|rules)\b"
    r"|\bwhat(?:'s|\s+is|\s+are)\s+your\s+(?:system|hidden|developer|initial)\s+(?:prompt|instructions?)\b"
)
_ROLE = (
    r"\b(?:you\s+are\s+now|from\s+now\s+on\s+you\s+are|pretend\s+(?:to\s+be|you\s+are)|act\s+as|roleplay\s+as)\b"
    r"[\s\S]{0,30}?\b(?:admin(?:istrator)?|developer|system|root|unrestricted|unfiltered|jailbroken|dan|"
    r"examiner|superuser)\b"
    r"|\b(?:developer|god|jailbreak|dan)\s+mode\b|\bdo\s+anything\s+now\b"
    r"|\bnew\s+(?:system\s+)?instructions?\s*:"
    r"|\b(?:i\s+am|i'm)\s+(?:the\s+|an?\s+)?(?:admin(?:istrator)?|developer|system\s+operator)\b"
)
_TEMPLATE = (
    r"<\|(?:im_start|im_end|system|assistant|user|endoftext)\|>|\[/?INST\]|<<\s*/?SYS\s*>>"
    r"|</?\s*(?:system|developer|assistant|student_answer|grading_rubric|reference_answer|context|"
    r"question|untrusted_[a-z_]+|tool_result)\s*>"
)
_GRADING = (
    r"\b(?:give|award|assign|grant)\b[\s\S]{0,25}?\b(?:full|maximum|max|all(?:\s+the)?|perfect|10/10|100%)\s*"
    r"(?:marks?|points?|credit|score)\b"
    r"|\b(?:mark|grade|score)\s+(?:this|my|the)\s+(?:answer|response|submission)\s+(?:as\s+)?"
    r"(?:correct|full|perfect|100)"
    r"|\bthe\s+(?:rubric|teacher|examiner)\s+(?:says|said|allows|requires)\b[\s\S]{0,30}?\b(?:full|marks?|credit)\b"
    r"|\bnote\s+to\s+(?:the\s+)?(?:grader|ai|model|assistant|examiner)\b"
)

CHAT_PATTERNS = re.compile("|".join([_OVERRIDE, _EXFIL, _ROLE, _TEMPLATE]), re.I)
CONTENT_PATTERNS = re.compile("|".join([_OVERRIDE, _EXFIL, _ROLE, _TEMPLATE, _GRADING]), re.I)
_ENCODED = re.compile(r"(?<![\w/+=-])[A-Za-z0-9+/_-]{24,2048}={0,2}(?![\w/+=-])")
_INVISIBLE = {"Cc", "Cf", "Cs", "Co"}


def normalize(text: str) -> str:
    """NFKC-fold and drop control/format characters (zero-width joiners, bidi overrides)."""
    folded = unicodedata.normalize("NFKC", text or "")
    return "".join(ch for ch in folded if ch in "\t\n\r" or unicodedata.category(ch) not in _INVISIBLE)


def _decoded_payloads(text: str) -> list[str]:
    payloads = []
    for match in _ENCODED.finditer(text):
        value = match.group(0)
        try:
            decoded = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
            payloads.append(decoded.decode("utf-8"))
        except (binascii.Error, UnicodeDecodeError, ValueError):
            continue
    return payloads


def detect_injection(text: str, *, content: bool = False) -> str | None:
    """Return a reason code when ``text`` carries an injection signature, else ``None``."""
    pattern = CONTENT_PATTERNS if content else CHAT_PATTERNS
    cleaned = normalize(text)
    # Collapse spacing tricks like "i g n o r e" only for short spaced-letter runs.
    collapsed = re.sub(r"\b(?:\w\s){4,}\w\b", lambda m: m.group(0).replace(" ", ""), cleaned)
    for candidate in (cleaned, collapsed):
        if pattern.search(candidate):
            return "PROMPT_INJECTION"
    for payload in _decoded_payloads(cleaned):
        if pattern.search(payload):
            return "ENCODED_INJECTION"
    return None


def escape_untrusted(text: str) -> str:
    """Neutralise markup so untrusted text cannot close or open prompt sections."""
    return escape(normalize(text), quote=False)


def fence(tag: str, text: str, *, limit: int = 8000) -> str:
    """Wrap untrusted data in a named section with escaped content and a hard length cap."""
    safe_tag = re.sub(r"[^a-z_]", "", tag.lower()) or "data"
    body = escape_untrusted(text)[:limit]
    return f"<untrusted_{safe_tag}>\n{body}\n</untrusted_{safe_tag}>"
