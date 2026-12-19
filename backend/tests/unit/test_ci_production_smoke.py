"""Offline regression tests for Exam Arena deployment smoke test script.

These unit tests mock HTTP calls and verify script logic, exit codes, and failure handling.
"""
import sys
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from pathlib import Path
from unittest.mock import patch

import pytest

# Add scripts directory to path
repo_root = Path(__file__).resolve().parents[3]
scripts_dir = repo_root / "scripts"
for p in (str(repo_root), str(scripts_dir)):
    if p not in sys.path:
        sys.path.insert(0, p)

import ci_production_smoke as smoke


@pytest.fixture(autouse=True)
def reset_smoke_state():
    smoke.RESULTS.clear()


def test_wait_for_frontend_success():
    with patch.object(smoke, "http", return_value=(200, {}, "<html><body>Exam Arena</body></html>")):
        smoke.wait_for_frontend()
    assert any(name == "Frontend Accessibility" and status == "PASS" for name, status, _ in smoke.RESULTS)


def test_wait_for_frontend_retries_429_respecting_retry_after(monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr(smoke, "WAIT_SECONDS", 30)
    monkeypatch.setattr(smoke.time, "sleep", sleeps.append)
    responses = [
        (429, {"retry-after": "6", "x-vercel-id": "sin1::abc"}, "rate limited"),
        (200, {}, "<!doctype html><html><body>Exam Arena</body></html>"),
    ]
    with patch.object(smoke, "http", side_effect=responses):
        smoke.wait_for_frontend()
    assert sleeps == [6.0]
    assert any(name == "Frontend Accessibility" and status == "PASS" for name, status, _ in smoke.RESULTS)


def test_wait_for_frontend_failure_compacts_html_error(monkeypatch):
    monkeypatch.setattr(smoke, "WAIT_SECONDS", 0.01)
    big_html = "<!DOCTYPE html><html>" + ("x" * 5000) + "</html>"
    with patch.object(smoke, "http", return_value=(500, {"server": "Vercel"}, big_html)), patch("time.sleep"):
        with pytest.raises(AssertionError, match="HTML error page") as exc_info:
            smoke.wait_for_frontend()
    assert len(str(exc_info.value)) < 250


def test_wait_for_api_health_success(monkeypatch):
    sha = "a" * 40
    monkeypatch.setattr(smoke, "EXPECTED_SHA", sha)
    payload = {"status": "ok", "service": "exam-arena-api", "git_commit": sha}
    headers = {"x-content-type-options": "nosniff", "x-frame-options": "DENY", "referrer-policy": "no-referrer"}
    with patch.object(smoke, "http", return_value=(200, headers, payload)):
        result, resp_headers = smoke.wait_for_api_health()
    assert result["status"] == "ok"
    assert resp_headers["x-content-type-options"] == "nosniff"
    assert any(name == "FastAPI Health" and status == "PASS" for name, status, _ in smoke.RESULTS)


def test_wait_for_api_health_recovers_from_429_and_500(monkeypatch):
    sha = "a" * 40
    monkeypatch.setattr(smoke, "EXPECTED_SHA", sha)
    monkeypatch.setattr(smoke, "WAIT_SECONDS", 30)
    sleeps: list[float] = []
    monkeypatch.setattr(smoke.time, "sleep", sleeps.append)
    responses = [
        (429, {"retry-after": "3"}, {"detail": "Too many requests"}),
        (500, {"x-vercel-id": "iad1::xyz"}, "<!DOCTYPE html><html>error</html>"),
        (200, {}, {"status": "ok", "service": "exam-arena-api", "git_commit": sha}),
    ]
    with patch.object(smoke, "http", side_effect=responses):
        result, _ = smoke.wait_for_api_health()
    assert result["git_commit"] == sha
    assert sleeps[0] == 3.0


def test_stale_api_revision_cannot_pass(monkeypatch):
    monkeypatch.setattr(smoke, "EXPECTED_SHA", "a" * 40)
    monkeypatch.setattr(smoke, "WAIT_SECONDS", 0.01)
    payload = {"status": "ok", "git_commit": "b" * 40}
    with patch.object(smoke, "http", return_value=(200, {}, payload)), patch("time.sleep"):
        with pytest.raises(AssertionError, match="different or unknown revision"):
            smoke.wait_for_api_health()


@pytest.mark.parametrize("bad_sha", ["", "short", "A" * 40, "z" * 40])
def test_invalid_expected_revision_fails_before_http(monkeypatch, bad_sha):
    monkeypatch.setattr(smoke, "EXPECTED_SHA", bad_sha)
    with patch.object(smoke, "http") as http:
        assert smoke.main() == 1
        http.assert_not_called()


def test_check_security_headers_pass_and_blocked():
    smoke.check_security_headers(
        {
            "x-content-type-options": "nosniff",
            "x-frame-options": "DENY",
            "referrer-policy": "strict-origin-when-cross-origin",
        }
    )
    assert any(name == "API Security Headers" and status == "PASS" for name, status, _ in smoke.RESULTS)

    smoke.RESULTS.clear()
    smoke.check_security_headers({"x-content-type-options": "nosniff"})
    assert any(
        name == "API Security Headers" and status == "BLOCKED" and "x-frame-options" in detail
        for name, status, detail in smoke.RESULTS
    )


def test_check_infrastructure_readiness_success_and_degraded_redis():
    payload = {"status": "ready", "database": "connected", "redis": "connected", "import_mode": "numbered_pdf"}
    with patch.object(smoke, "http", return_value=(200, {}, payload)):
        smoke.check_infrastructure_readiness()
    assert any(name == "PostgreSQL Readiness" and status == "PASS" for name, status, _ in smoke.RESULTS)
    assert any(name == "Redis Readiness" and status == "PASS" for name, status, _ in smoke.RESULTS)
    assert any(name == "Import Configuration" and status == "PASS" for name, status, _ in smoke.RESULTS)

    smoke.RESULTS.clear()
    degraded = {"status": "ready", "database": "connected", "redis": "degraded"}
    with patch.object(smoke, "http", return_value=(200, {}, degraded)):
        smoke.check_infrastructure_readiness()
    assert any(name == "PostgreSQL Readiness" and status == "PASS" for name, status, _ in smoke.RESULTS)
    assert any(name == "Redis Readiness" and status == "BLOCKED" for name, status, _ in smoke.RESULTS)


def test_check_infrastructure_readiness_fails_when_db_disconnected():
    payload = {"status": "ready", "database": "disconnected", "redis": "connected"}
    with patch.object(smoke, "http", return_value=(200, {}, payload)) as mock_http:
        with pytest.raises(AssertionError, match="PostgreSQL reported status: disconnected"):
            smoke.check_infrastructure_readiness()
    assert mock_http.call_count == 1  # Does not swallow AssertionError or retry


def test_check_worker_status_pass_and_blocked():
    with patch.object(smoke, "http", return_value=(200, {}, {"worker_available": True})):
        smoke.check_worker_status()
    assert any(name == "Worker Heartbeat" and status == "PASS" for name, status, _ in smoke.RESULTS)

    smoke.RESULTS.clear()
    payload = {
        "service": "exam-arena-worker",
        "worker_available": False,
        "detail": "No active worker detected",
    }
    with patch.object(smoke, "http", return_value=(503, {}, payload)):
        smoke.check_worker_status()
    assert any(name == "Worker Heartbeat" and status == "BLOCKED" for name, status, _ in smoke.RESULTS)


def test_check_auth_boundaries_enforces_401_and_retries_transient_429(monkeypatch):
    monkeypatch.setattr(smoke.time, "sleep", lambda _: None)
    responses = [
        (429, {"retry-after": "1"}, {"detail": "throttled"}),
        (401, {}, {"detail": "Not authenticated"}),
        (401, {}, {"detail": "Invalid token"}),
        (401, {}, {"detail": "Not authenticated"}),
    ]
    with patch.object(smoke, "http", side_effect=responses):
        smoke.check_auth_boundaries()
    assert any(name == "Exams Auth Boundary" and status == "PASS" for name, status, _ in smoke.RESULTS)
    assert any(name == "Token Boundary" and status == "PASS" for name, status, _ in smoke.RESULTS)
    assert any(name == "Auth Profile Boundary" and status == "PASS" for name, status, _ in smoke.RESULTS)


def test_check_auth_boundaries_fails_when_anonymous_allowed():
    with patch.object(smoke, "http", return_value=(200, {}, {"items": []})):
        with pytest.raises(AssertionError, match="Exams Auth Boundary"):
            smoke.check_auth_boundaries()


def test_check_authenticated_exam_schema_variants(monkeypatch):
    monkeypatch.delenv("PROD_SMOKE_BEARER_TOKEN", raising=False)
    smoke.check_authenticated_exam_schema()
    assert any(name == "Exam Schema Validation" and status == "NOT RUN" for name, status, _ in smoke.RESULTS)

    smoke.RESULTS.clear()
    monkeypatch.setenv("PROD_SMOKE_BEARER_TOKEN", "synthetic-token")
    valid = [{"id": 1, "name": "Midterm", "type": "MCQ", "duration": 60, "status": "PUBLISHED"}]
    with patch.object(smoke, "http", return_value=(200, {}, valid)):
        smoke.check_authenticated_exam_schema()
    assert any(name == "Exam Schema Validation" and status == "PASS" for name, status, _ in smoke.RESULTS)

    smoke.RESULTS.clear()
    with patch.object(smoke, "http", return_value=(200, {}, [])):
        smoke.check_authenticated_exam_schema()
    assert any(name == "Exam Schema Validation" and status == "PASS" for name, status, _ in smoke.RESULTS)

    smoke.RESULTS.clear()
    with patch.object(smoke, "http", return_value=(200, {}, [{"id": 1, "name": "Incomplete"}])):
        with pytest.raises(AssertionError, match="missing fields"):
            smoke.check_authenticated_exam_schema()


def test_parse_retry_after_and_safe_headers():
    now = datetime(2026, 12, 20, 0, 0, 0, tzinfo=UTC)
    assert smoke.parse_retry_after({"retry-after": "5"}, now=now) == 5.0
    assert smoke.parse_retry_after({"retry-after": "0"}, now=now) == 1.0
    assert smoke.parse_retry_after({"retry-after": "999"}, max_delay=15.0, now=now) == 15.0
    http_date = format_datetime(now + timedelta(seconds=8), usegmt=True)
    assert smoke.parse_retry_after({"retry-after": http_date}, now=now) == pytest.approx(8.0, abs=1.0)
    assert smoke.parse_retry_after({"retry-after": "bad"}, now=now) is None
    assert smoke.parse_retry_after({"retry-after": "nan"}, now=now) is None

    header_str = smoke.safe_diagnostic_headers(
        {"x-vercel-id": "bom1::123", "authorization": "Bearer secret", "set-cookie": "sid=abc"}
    )
    assert "x-vercel-id=bom1::123" in header_str
    assert "secret" not in header_str
    assert "sid=abc" not in header_str
