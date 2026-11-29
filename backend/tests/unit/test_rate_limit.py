"""Credential endpoint rate limiting (login lockout and signup flood)."""

import pytest

from app.core import rate_limit
from app.core.models import Role
from app.core.rate_limit import RateLimiter, SlidingWindowLimiter
from tests.factories.user_factory import create_user_factory


def test_sliding_window_blocks_then_recovers():
    limiter = SlidingWindowLimiter(limit=2, window_seconds=10)
    limiter.hit("k", now=0)
    limiter.hit("k", now=1)
    assert limiter.retry_after("k", now=2) == 8
    assert limiter.retry_after("other", now=2) == 0
    assert limiter.retry_after("k", now=10.5) == 0  # first hit aged out


def test_reset_clears_one_key():
    limiter = SlidingWindowLimiter(limit=1, window_seconds=60)
    limiter.hit("a", now=0)
    limiter.hit("b", now=0)
    limiter.reset("a")
    assert limiter.retry_after("a", now=1) == 0
    assert limiter.retry_after("b", now=1) > 0


@pytest.mark.asyncio
async def test_repeated_failed_logins_are_throttled(client, db_session, monkeypatch):
    monkeypatch.setattr(
        rate_limit, "login_failures_per_client", RateLimiter("t-login", 3, 900)
    )
    import app.auth.router as auth_router

    monkeypatch.setattr(
        auth_router, "login_failures_per_client", rate_limit.login_failures_per_client
    )
    await create_user_factory(db_session, email="victim@test.dev", role=Role.STUDENT)
    await db_session.commit()

    for _ in range(3):
        bad = await client.post(
            "/api/v1/auth/login", json={"email": "victim@test.dev", "password": "nope"}
        )
        assert bad.status_code == 401
    blocked = await client.post(
        "/api/v1/auth/login",
        json={"email": "victim@test.dev", "password": "TestPass123!"},
    )
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0


@pytest.mark.asyncio
async def test_successful_login_clears_client_failures(client, db_session, monkeypatch):
    import app.auth.router as auth_router

    limiter = RateLimiter("t-login-ok", 3, 900)
    monkeypatch.setattr(auth_router, "login_failures_per_client", limiter)
    await create_user_factory(db_session, email="ok@test.dev", role=Role.STUDENT)
    await db_session.commit()

    creds = {"email": "ok@test.dev", "password": "TestPass123!"}
    for _ in range(2):
        await client.post("/api/v1/auth/login", json={**creds, "password": "x"})
    assert (await client.post("/api/v1/auth/login", json=creds)).status_code == 200
    for _ in range(2):
        await client.post("/api/v1/auth/login", json={**creds, "password": "x"})
    assert (await client.post("/api/v1/auth/login", json=creds)).status_code == 200


@pytest.mark.asyncio
async def test_signup_flood_is_throttled(client, monkeypatch):
    import app.auth.router as auth_router

    monkeypatch.setattr(auth_router, "signups_per_client", RateLimiter("t-signup", 1, 3600))
    payload = {
        "email": "flood@test.dev",
        "name": "Flood",
        "password": "StrongPass123!",
        "phoneNo": "9876543210",
        "pincode": "110001",
        "city": "Delhi",
        "state": "Delhi",
        "country": "India",
        "dateOfBirth": "2005-01-01T00:00:00Z",
        "role": "STUDENT",
    }
    first = await client.post("/api/v1/auth/signup", json=payload)
    assert first.status_code == 200, first.text
    second = await client.post(
        "/api/v1/auth/signup", json={**payload, "email": "flood2@test.dev"}
    )
    assert second.status_code == 429
