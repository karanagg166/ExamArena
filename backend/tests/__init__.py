"""Test package.

Runs before ``tests/conftest.py`` imports the app, so settings are built with
these defaults. A developer's ``../.env`` holds live provider keys; without this
the API tests would call real LLMs (slow, billed, nondeterministic). An explicit
environment variable still wins.
"""

import os

os.environ.setdefault("AI_PROVIDER_MODE", "stub")
