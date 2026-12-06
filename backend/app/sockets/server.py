"""FastAPI WebSocket server endpoints and event dispatchers with strict authentication and RBAC."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select

import app.core.database as db
from app.auth.token_blacklist import is_token_blacklisted
from app.core.config import settings
from app.core.models import Role, StudentExam, StudentExamStatus
from app.core.security import decode_token_claims
from app.exams.crud import get_exam_by_id
from app.exams.permissions import can_manage_exam
from app.sockets.events.exam import (
    create_exam_join_event,
    create_exam_submit_event,
    create_exam_time_sync_event,
)
from app.sockets.events.presence import (
    create_presence_join_event,
)
from app.sockets.events.proctoring import (
    create_proctoring_termination_event,
)
from app.sockets.manager import manager
from app.sockets.namespaces import exam_room
from app.students.crud import get_student_by_user_id
from app.teachers.crud import get_teacher_by_user_id
from app.users.crud import get_user_by_id
from app.users.schemas import UserResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["sockets"])


def is_allowed_ws_origin(websocket: WebSocket) -> bool:
    headers = getattr(websocket, "headers", None)
    if not isinstance(headers, Mapping):
        return True
    origin = headers.get("origin")
    if not isinstance(origin, str) or not origin.strip():
        return True
    allowed = {
        o.strip().rstrip("/") for o in settings.ALLOWED_ORIGINS.split(",") if o.strip()
    }
    return origin.strip().rstrip("/") in allowed


async def authenticate_websocket(websocket: WebSocket) -> UserResponse | None:
    """Extract and verify JWT credentials from WebSocket cookies, query params, or headers."""
    token = websocket.cookies.get("access_token") or websocket.query_params.get("token")
    if not token:
        auth_header = websocket.headers.get("authorization")
        if auth_header and auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()

    if not token:
        return None

    claims = decode_token_claims(token)
    if not claims:
        return None

    jti = claims.get("jti")
    if jti:
        try:
            if await is_token_blacklisted(jti):
                return None
        except Exception:
            return None

    user_id = claims.get("sub")
    if not user_id:
        return None

    user = await get_user_by_id(str(user_id))
    return user


async def get_active_attempt_id(student_id: str, exam_id: str) -> str | None:
    """The student's IN_PROGRESS attempt at ``exam_id``, if there is one."""
    async with db.get_session() as session:
        return await session.scalar(
            select(StudentExam.id)
            .where(
                StudentExam.studentId == student_id,
                StudentExam.examId == exam_id,
                StudentExam.status == StudentExamStatus.IN_PROGRESS,
            )
            .limit(1)
        )


async def authorize_exam_access(
    user: UserResponse, exam_id: str
) -> tuple[bool, Any | None, Any | None]:
    """Verify that an authenticated user has legitimate access to an exam room."""
    exam = await get_exam_by_id(exam_id)
    if not exam:
        return False, None, None

    if user.role == Role.ADMIN:
        return True, exam, None

    if user.role in (Role.TEACHER, Role.PRINCIPAL):
        teacher = await get_teacher_by_user_id(user.id)
        if not teacher:
            return False, exam, None
        # Enforce cross-school isolation
        if (
            exam.teacher
            and exam.teacher.schoolId
            and teacher.schoolId
            and exam.teacher.schoolId != teacher.schoolId
        ):
            return False, exam, teacher
        if not await can_manage_exam(user, exam):
            return False, exam, teacher
        return True, exam, teacher

    if user.role == Role.STUDENT:
        student = await get_student_by_user_id(user.id)
        if not student:
            return False, exam, None
        if not student.schoolId or not student.classId:
            return False, exam, student
        if not exam.isPublished:
            return False, exam, student
        # Strict school isolation: student must belong to exam teacher's school
        if exam.teacher and exam.teacher.schoolId:
            if student.schoolId != exam.teacher.schoolId:
                return False, exam, student
        # The room carries other students' submit and termination events, so
        # only a student who is sitting this exam right now may listen.
        if not await get_active_attempt_id(student.id, exam_id):
            return False, exam, student
        return True, exam, student

    return False, exam, None


@router.websocket("/ws")
async def general_websocket_endpoint(websocket: WebSocket):
    """General WebSocket connection for notifications and presence with tenant-isolated rooms."""
    if not is_allowed_ws_origin(websocket):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Origin not allowed")
        return
    user = await authenticate_websocket(websocket)
    if not user:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Unauthorized")
        return

    # Derive school-scoped room for multi-tenant isolation
    school_id = None
    if user.role == Role.STUDENT:
        student = await get_student_by_user_id(user.id)
        school_id = student.schoolId if student else None
    elif user.role in (Role.TEACHER, Role.PRINCIPAL):
        teacher = await get_teacher_by_user_id(user.id)
        school_id = teacher.schoolId if teacher else None

    room = f"school_{school_id}" if school_id else f"user_{user.id}"
    await manager.connect(websocket, room)
    try:
        while True:
            data: dict[str, Any] = await websocket.receive_json()
            event = data.get("event")

            if event == "heartbeat":
                await manager.send_personal_message(
                    {"event": "heartbeat:ack", "status": "ok"}, websocket
                )
            elif event == "presence:join":
                # User identity and role derived strictly from authenticated session
                user_id = user.id
                role = user.role
                evt = create_presence_join_event(user_id, role, room)
                await manager.broadcast(room, evt, exclude=websocket)
            else:
                logger.debug(
                    "Ignored unprivileged or unknown event on /ws: %s from user %s",
                    event,
                    user.id,
                )
    except WebSocketDisconnect:
        manager.disconnect(websocket, room)
    except Exception as e:
        logger.warning("Error in general websocket loop: %s", e)
        manager.disconnect(websocket, room)


@router.websocket("/ws/exam/{exam_id}")
async def exam_websocket_endpoint(websocket: WebSocket, exam_id: str):
    """Realtime exam room with strict authentication, RBAC, and tenant boundaries."""
    if not is_allowed_ws_origin(websocket):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Origin not allowed")
        return
    user = await authenticate_websocket(websocket)
    if not user:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Unauthorized")
        return

    is_authorized, exam, profile = await authorize_exam_access(user, exam_id)
    if not is_authorized:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Forbidden: Access denied to this exam room",
        )
        return

    # A student may only announce their own attempt, never one named in a payload.
    own_attempt_id = (
        await get_active_attempt_id(profile.id, exam_id)
        if user.role == Role.STUDENT and profile is not None
        else None
    )

    room = exam_room(exam_id)
    await manager.connect(websocket, room)
    try:
        while True:
            data: dict[str, Any] = await websocket.receive_json()
            event = data.get("event")
            payload = data.get("data", {})

            if event == "heartbeat":
                await manager.send_personal_message(
                    {"event": "heartbeat:ack", "examId": exam_id}, websocket
                )

            elif event == "exam:join":
                # Derive identity strictly from authenticated session
                evt = create_exam_join_event(exam_id, user.id, user.role)
                await manager.broadcast(room, evt, exclude=websocket)

            elif event == "exam:submit":
                if user.role == Role.STUDENT:
                    student_id = profile.id if profile else user.id
                    attempt_id = own_attempt_id or ""
                else:
                    student_id = user.id
                    attempt_id = str(payload.get("attemptId", "")).strip()[:100]
                evt = create_exam_submit_event(exam_id, student_id, attempt_id)
                await manager.broadcast(room, evt, exclude=websocket)

            elif event == "exam:time_sync":
                # Only teachers, principals, or admins managing this exam can synchronize time
                if user.role not in (Role.TEACHER, Role.PRINCIPAL, Role.ADMIN):
                    logger.warning(
                        "Student %s attempted unauthorized timer sync in exam %s",
                        user.id,
                        exam_id,
                    )
                    await manager.send_personal_message(
                        {"error": "Unauthorized to synchronize timer", "event": "error"},
                        websocket,
                    )
                    continue

                try:
                    rem_seconds = int(payload.get("remainingSeconds", 0))
                except (ValueError, TypeError):
                    rem_seconds = 0

                # Validate remaining seconds are non-negative and within reasonable bounds
                duration_val = getattr(exam, "duration", None)
                max_allowed = (duration_val * 60 + 3600) if duration_val else 86400
                if rem_seconds < 0 or rem_seconds > max_allowed:
                    await manager.send_personal_message(
                        {"error": "Invalid remainingSeconds value", "event": "error"},
                        websocket,
                    )
                    continue

                evt = create_exam_time_sync_event(exam_id, rem_seconds)
                await manager.broadcast(room, evt, exclude=websocket)

            elif event == "proctoring:warning":
                await manager.send_personal_message(
                    {"event": "error", "error": "Report warnings through the attempt API"},
                    websocket,
                )

            elif event == "proctoring:terminate":
                # Privileged action: students cannot trigger exam termination
                if user.role not in (Role.TEACHER, Role.PRINCIPAL, Role.ADMIN):
                    logger.warning(
                        "Student %s attempted unauthorized proctoring termination in exam %s",
                        user.id,
                        exam_id,
                    )
                    await manager.send_personal_message(
                        {"error": "Unauthorized to terminate exam", "event": "error"},
                        websocket,
                    )
                    continue

                student_id = str(payload.get("studentId", "")).strip()[:100]
                if not student_id:
                    await manager.send_personal_message(
                        {"error": "studentId is required for termination", "event": "error"},
                        websocket,
                    )
                    continue

                reason = str(payload.get("reason", "Maximum violations exceeded"))[:255]
                evt = create_proctoring_termination_event(exam_id, student_id, reason)
                await manager.broadcast(room, evt)

            else:
                # Do not blindly broadcast unvalidated or unknown payloads
                logger.debug(
                    "Refusing to broadcast unvalidated event '%s' from user %s in exam %s",
                    event,
                    user.id,
                    exam_id,
                )
    except WebSocketDisconnect:
        manager.disconnect(websocket, room)
    except Exception as e:
        logger.warning("Error in exam websocket loop (%s): %s", exam_id, e)
        manager.disconnect(websocket, room)
