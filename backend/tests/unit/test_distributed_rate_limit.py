"""Redis-backed limiter, trusted-proxy IP derivation, exam access-code limits."""

import os
import uuid

import pytest
import redis.asyncio as aioredis

import app.core.redis as app_redis
from app.core import rate_limit
from app.core.client_ip import resolve_client_ip
from app.core.rate_limit import RateLimiter
from app.core.security import hash_password
from tests.factories.world import build_school_world

# ── client IP ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("peer", "xff", "hops", "cidrs", "expected"),
    [
        # Default: never trust the header (spoofed value ignored).
        ("10.0.0.5", "6.6.6.6", 0, "", "10.0.0.5"),
        # One trusted hop (Render): rightmost entry is what the LB appended.
        ("10.0.0.5", "6.6.6.6, 203.0.113.9", 1, "", "203.0.113.9"),
        ("10.0.0.5", "203.0.113.9", 1, "", "203.0.113.9"),
        # Two hops: second from the right.
        ("10.0.0.5", "6.6.6.6, 203.0.113.9, 10.1.1.1", 2, "", "203.0.113.9"),
        # Fewer entries than hops -> header not built by our chain -> peer.
        ("10.0.0.5", "203.0.113.9", 2, "", "10.0.0.5"),
        # Garbage in the trusted slot -> peer.
        ("10.0.0.5", "not-an-ip", 1, "", "10.0.0.5"),
        # Port suffix is tolerated.
        ("10.0.0.5", "203.0.113.9:4567", 1, "", "203.0.113.9"),
        # CIDR mode: untrusted peer -> header ignored.
        ("198.51.100.7", "6.6.6.6", 0, "10.0.0.0/8", "198.51.100.7"),
        # CIDR mode: skip trusted proxies right-to-left.
        ("10.0.0.5", "6.6.6.6, 203.0.113.9, 10.2.2.2", 0, "10.0.0.0/8", "203.0.113.9"),
        # No header at all.
        ("10.0.0.5", None, 1, "", "10.0.0.5"),
        (None, None, 0, "", "unknown"),
    ],
)
def test_resolve_client_ip(peer, xff, hops, cidrs, expected):
    assert (
        resolve_client_ip(peer, xff, trusted_hops=hops, trusted_cidrs=cidrs) == expected
    )


@pytest.mark.asyncio
async def test_spoofed_forwarded_for_cannot_dodge_login_lockout(
    client, db_session, monkeypatch
):
    """With the safe default, rotating X-Forwarded-For does not reset limits."""
    import app.auth.router as auth_router

    monkeypatch.setattr(
        auth_router, "login_failures_per_client", RateLimiter("t-spoof", 2, 900)
    )
    for i in range(2):
        await client.post(
            "/api/v1/auth/login",
            json={"email": "x@test.dev", "password": "bad"},
            headers={"X-Forwarded-For": f"1.2.3.{i}"},
        )
    blocked = await client.post(
        "/api/v1/auth/login",
        json={"email": "x@test.dev", "password": "bad"},
        headers={"X-Forwarded-For": "9.9.9.9"},
    )
    assert blocked.status_code == 429


# ── distributed limiter ────────────────────────────────────────────────────

REDIS_URL = os.getenv("REDIS_URL", "")


@pytest.fixture
async def real_redis():
    if not REDIS_URL:
        pytest.skip("REDIS_URL not configured")
    client = aioredis.from_url(REDIS_URL, decode_responses=True)
    try:
        await client.ping()
    except Exception:
        pytest.skip("Redis not reachable")
    previous = app_redis.redis_client
    app_redis.redis_client = client
    yield client
    app_redis.redis_client = previous
    await client.aclose()


@pytest.mark.asyncio
async def test_limit_is_shared_across_workers(real_redis):
    name = f"t-shared-{uuid.uuid4().hex[:6]}"
    worker_a = RateLimiter(name, 3, 60)
    worker_b = RateLimiter(name, 3, 60)  # separate process-local state
    await worker_a.hit("k")
    await worker_b.hit("k")
    assert await worker_a.retry_after("k") == 0
    await worker_a.hit("k")
    # Worker B never saw 3 hits locally but sees the shared window.
    assert worker_b.local.retry_after("k") == 0
    assert 0 < await worker_b.retry_after("k") <= 60
    await worker_b.reset("k")
    assert await worker_a.retry_after("k") == 0


class _BrokenRedis:
    async def eval(self, *args, **kwargs):
        raise ConnectionError("redis down")

    async def delete(self, *names):
        raise ConnectionError("redis down")


@pytest.mark.asyncio
async def test_redis_failure_falls_back_to_local_window(monkeypatch):
    monkeypatch.setattr(app_redis, "redis_client", _BrokenRedis())
    limiter = RateLimiter("t-broken", 2, 60)
    await limiter.hit("k")
    assert await limiter.retry_after("k") == 0
    await limiter.hit("k")
    assert await limiter.retry_after("k") > 0  # still enforced, per process


# ── exam access password guessing ──────────────────────────────────────────


@pytest.mark.asyncio
async def test_access_password_guessing_is_limited(
    db_session, auth_client_factory, monkeypatch
):
    monkeypatch.setattr(
        rate_limit, "exam_access_failures", RateLimiter("t-exam-access", 3, 900)
    )
    world = await build_school_world(db_session, "pw")
    world.exam.isPublic = False
    world.exam.accessPassword = hash_password("Correct-Horse-1")
    await db_session.commit()

    student = await auth_client_factory(world.student_user)
    body = {"examId": world.exam.id, "accessPassword": "wrong"}
    for _ in range(3):
        res = await student.post("/api/v1/attempts/start", json=body)
        assert res.status_code == 400, res.text

    blocked = await student.post(
        "/api/v1/attempts/start",
        json={"examId": world.exam.id, "accessPassword": "Correct-Horse-1"},
    )
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "RATE_LIMITED"
    assert int(blocked.headers["Retry-After"]) > 0

    await rate_limit.exam_access_failures.reset(f"{world.student.id}:{world.exam.id}")
    ok = await student.post(
        "/api/v1/attempts/start",
        json={"examId": world.exam.id, "accessPassword": "Correct-Horse-1"},
    )
    assert ok.status_code == 201, ok.text


def test_bad_config_never_blocks_boot_or_requests(monkeypatch):
    from app.core.client_ip import parse_cidrs
    from app.core.config import Settings

    monkeypatch.setenv("EXAM_ACCESS_MAX_FAILURES", "lots")
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "")
    cfg = Settings()
    assert cfg.EXAM_ACCESS_MAX_FAILURES == 5 and cfg.TRUSTED_PROXY_HOPS is None
    assert parse_cidrs("10.0.0.0/8, not-a-cidr") == parse_cidrs("10.0.0.0/8")


def test_vercel_trusts_its_edge_header_by_default(monkeypatch):
    from app.core import client_ip
    from app.core.config import settings

    monkeypatch.setattr(settings, "TRUSTED_PROXY_HOPS", None)
    monkeypatch.delenv("VERCEL", raising=False)
    assert client_ip.default_trusted_hops() == 0
    monkeypatch.setenv("VERCEL", "1")
    assert client_ip.default_trusted_hops() == 1
    monkeypatch.setattr(settings, "TRUSTED_PROXY_HOPS", 0)
    assert client_ip.default_trusted_hops() == 0
