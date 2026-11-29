"""Static guard: async authorization helpers must always be awaited.

A forgotten ``await`` turns the decision into a coroutine object, which is
truthy, so ``if not can_manage_exam(...)`` would silently allow everything.
"""

import re
from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "app"
HELPERS = ("can_manage_exam", "can_view_exam_metadata", "authz.check")


def test_async_authz_helpers_are_awaited():
    offenders = []
    for path in APP.rglob("*.py"):
        for lineno, line in enumerate(path.read_text().splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith(("def ", "async def ", "#", "from ", "import ")):
                continue
            for helper in HELPERS:
                for match in re.finditer(re.escape(helper) + r"\(", line):
                    prefix = line[: match.start()]
                    if not prefix.rstrip().endswith("await") and "patch(" not in line:
                        offenders.append(f"{path.relative_to(APP)}:{lineno}: {stripped}")
    assert not offenders, "\n".join(offenders)
