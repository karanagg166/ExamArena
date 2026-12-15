from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_health_liveness_endpoint():
    """Verify liveness probe returns 200 with service metadata and git_commit."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        for path in ["/health", "/health/live", "/api/health", "/api/health/live"]:
            resp = await client.get(path)
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "ok"
            assert data["service"] == "exam-arena-api"
            assert "git_commit" in data

        for path in ["/ready", "/api/ready"]:
            resp = await client.get(path)
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "ready"


@pytest.mark.asyncio
async def test_health_readiness_connected():
    """Verify readiness returns 200 when database and redis are healthy."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        with patch("app.core.redis.get_redis") as mock_get_redis:
            mock_redis = AsyncMock()
            mock_redis.ping.return_value = True
            mock_get_redis.return_value = mock_redis

            resp = await client.get("/health/ready")
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "ready"
            assert data["database"] == "connected"


@pytest.mark.asyncio
async def test_health_readiness_fails_when_db_down():
    """Verify readiness returns 503 when database is unreachable."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        with patch("app.core.database.get_session") as mock_session_ctx:
            mock_session_ctx.side_effect = Exception("DB connection timeout")

            resp = await client.get("/health/ready")
            assert resp.status_code == 503
            data = resp.json()
            assert data["status"] == "unready"
            assert data["database"] == "disconnected"
            assert any("DATABASE_UNAVAILABLE" in err or "DB connection timeout" in err for err in data["errors"])


@pytest.mark.asyncio
async def test_vercel_initializes_redis_once_during_requests(monkeypatch):
    import asyncio

    from app.core import redis
    from app.main import lifespan

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setattr(app.state, "draining", False, raising=False)
    monkeypatch.setattr(redis, "redis_client", None)
    client = AsyncMock()
    client.ping.return_value = True

    async def connect():
        await asyncio.sleep(0)
        redis.redis_client = client

    with patch("app.main.connect_redis", side_effect=connect) as connect_mock:
        async with lifespan(app):
            connect_mock.assert_not_awaited()
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
                responses = await asyncio.gather(http.get("/api/health/ready"), http.get("/ready"))
            assert all(response.json()["redis"] == "connected" for response in responses)
            connect_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_direct_deployment_identifies_build_without_inventing_git_revision(monkeypatch):
    monkeypatch.setenv("VERCEL_GIT_COMMIT_SHA", "")
    monkeypatch.delenv("GIT_COMMIT", raising=False)
    monkeypatch.setenv("VERCEL_DEPLOYMENT_ID", "dpl_test")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.get("/api/health")
    assert response.json()["git_commit"] is None
    assert response.json()["deployment_id"] == "dpl_test"
