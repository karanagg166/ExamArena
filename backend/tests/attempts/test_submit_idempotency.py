"""Idempotency-Key on attempt submission: replay, conflict and passthrough."""

import asyncio
import uuid

import pytest

from tests.factories.world import build_school_world


async def _start(db_session, auth_client_factory):
    world = await build_school_world(db_session, "idem")
    await db_session.commit()
    student = await auth_client_factory(world.student_user)
    started = await student.post(
        "/api/v1/attempts/start", json={"examId": world.exam.id}
    )
    assert started.status_code == 201, started.text
    return student, started.json()["id"]


@pytest.mark.asyncio
async def test_retried_submit_replays_original_success(db_session, auth_client_factory):
    student, attempt_id = await _start(db_session, auth_client_factory)
    key = {"Idempotency-Key": str(uuid.uuid4())}
    body = {"id": attempt_id, "answers": []}

    first = await student.post("/api/v1/attempts/submit", json=body, headers=key)
    assert first.status_code == 200, first.text
    retry = await student.post("/api/v1/attempts/submit", json=body, headers=key)
    assert retry.status_code == 200
    assert retry.headers["idempotent-replayed"] == "true"
    assert retry.json() == first.json()

    # Without a key the legacy state-machine answer is unchanged.
    plain = await student.post("/api/v1/attempts/submit", json=body)
    assert plain.status_code == 400


@pytest.mark.asyncio
async def test_key_reuse_with_different_body_is_rejected(
    db_session, auth_client_factory
):
    student, attempt_id = await _start(db_session, auth_client_factory)
    key = {"Idempotency-Key": str(uuid.uuid4())}
    ok = await student.post(
        "/api/v1/attempts/submit", json={"id": attempt_id, "answers": []}, headers=key
    )
    assert ok.status_code == 200
    reused = await student.post(
        "/api/v1/attempts/submit",
        json={"id": attempt_id, "answers": [], "extra": 1},
        headers=key,
    )
    assert reused.status_code == 422
    assert reused.json()["code"] == "IDEMPOTENCY_KEY_REUSED"


@pytest.mark.asyncio
async def test_concurrent_duplicates_execute_once(db_session, auth_client_factory):
    student, attempt_id = await _start(db_session, auth_client_factory)
    key = {"Idempotency-Key": str(uuid.uuid4())}
    body = {"id": attempt_id, "answers": []}
    results = await asyncio.gather(
        *[
            student.post("/api/v1/attempts/submit", json=body, headers=key)
            for _ in range(5)
        ]
    )
    codes = sorted(r.status_code for r in results)
    # Exactly one execution; others replay (200) or see it in flight (409).
    assert codes.count(200) >= 1
    assert set(codes) <= {200, 409}
    assert not any(r.status_code == 400 for r in results)


@pytest.mark.asyncio
async def test_invalid_key_is_rejected(db_session, auth_client_factory):
    student, attempt_id = await _start(db_session, auth_client_factory)
    res = await student.post(
        "/api/v1/attempts/submit",
        json={"id": attempt_id, "answers": []},
        headers={"Idempotency-Key": "bad key!"},
    )
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_expired_attempt_cannot_be_resubmitted(db_session, auth_client_factory):
    """Regression: an EXPIRED attempt was re-submittable once the deadline moved."""
    from app.core.models import StudentExam, StudentExamStatus

    student, attempt_id = await _start(db_session, auth_client_factory)
    attempt = await db_session.get(StudentExam, attempt_id)
    attempt.status = StudentExamStatus.EXPIRED
    attempt.marksObtained = 3.0
    await db_session.commit()  # started just now: still inside the duration

    res = await student.post(
        "/api/v1/attempts/submit", json={"id": attempt_id, "answers": []}
    )
    assert res.status_code == 400
    await db_session.refresh(attempt)
    assert attempt.status == StudentExamStatus.EXPIRED
    assert attempt.marksObtained == 3.0
