from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

import app.core.database as db
from app.api.deps import get_current_user
from app.audit.actions import AuditAction, AuditResourceType
from app.audit.service import record_audit_event
from app.core.models import JoinRequestStatus, Role
from app.core.school_access import SchoolAccess, resolve_staff_access
from app.join_requests.crud import (
    create_or_reopen_join_request,
    decide_join_request,
    get_class_by_join_code,
    get_join_request_by_id,
    get_join_requests_for_class,
    get_join_requests_for_school,
    get_join_requests_for_user,
)
from app.join_requests.schemas import (
    JoinByCodeRequest,
    JoinRequestDecision,
    JoinRequestResponse,
)
from app.school_class.crud import get_school_class_by_id
from app.students.crud import get_student_by_user_id
from app.teachers.crud import get_teacher_by_user_id
from app.users.schemas import UserResponse

router = APIRouter(prefix="/api/v1/join-requests", tags=["join-requests"])


async def _staff_access(current_user: UserResponse) -> SchoolAccess:
    async with db.get_session() as session:
        return await resolve_staff_access(current_user, session)


async def _get_authorized_teacher_id(
    current_user: UserResponse, school_id: str, class_id: str | None = None
) -> str:
    """Authorize a join-request reviewer from live school/class assignments.

    Principals review every class in their school; teachers only the classes
    they teach (primary teacher or TeacherClass assignment).
    """
    if current_user.role not in (Role.TEACHER, Role.PRINCIPAL, Role.ADMIN):
        raise HTTPException(
            status_code=403, detail="Only staff can manage join requests."
        )

    teacher = await get_teacher_by_user_id(current_user.id)
    if current_user.role == Role.ADMIN:
        return teacher.id if teacher else current_user.id

    access = await _staff_access(current_user)
    if access.school_id != school_id:
        raise HTTPException(status_code=403, detail="Access denied for this school.")
    if class_id is not None and not access.permits(school_id, class_id):
        raise HTTPException(
            status_code=403, detail="You can only manage requests for classes you teach."
        )
    return teacher.id if teacher else current_user.id


@router.post(
    "/join-by-code",
    response_model=JoinRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def join_by_code(
    payload: JoinByCodeRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    if current_user.role != Role.STUDENT:
        raise HTTPException(status_code=403, detail="Only students can join a class.")
    if await get_student_by_user_id(current_user.id):
        raise HTTPException(status_code=409, detail="Student profile already exists.")

    school_class = await get_class_by_join_code(payload.joinCode)
    if not school_class:
        raise HTTPException(status_code=404, detail="Invalid or expired join code.")
    try:
        req = await create_or_reopen_join_request(current_user.id, school_class)
        await record_audit_event(
            action=AuditAction.STUDENT_JOIN_REQUEST_SUBMITTED,
            resource_type=AuditResourceType.JOIN_REQUEST,
            resource_id=req.id,
            metadata={"classId": school_class.id, "className": school_class.name},
        )
        return req
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/me", response_model=list[JoinRequestResponse])
async def get_my_join_requests(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    if current_user.role != Role.STUDENT:
        raise HTTPException(
            status_code=403, detail="Only students can view these requests."
        )
    return await get_join_requests_for_user(current_user.id)


@router.get("/school/{school_id}", response_model=list[JoinRequestResponse])
async def get_school_join_requests(
    school_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    request_status: Annotated[JoinRequestStatus | None, Query(alias="status")] = None,
):
    """Get all student class join requests across all classes of a school for Principal/Teacher review."""
    if current_user.role not in (Role.TEACHER, Role.PRINCIPAL, Role.ADMIN):
        raise HTTPException(
            status_code=403, detail="Only staff can manage join requests."
        )
    if current_user.role == Role.ADMIN and school_id != "me":
        return await get_join_requests_for_school(school_id, request_status)

    access = await _staff_access(current_user)
    target_school_id = access.school_id if school_id == "me" else school_id
    await _get_authorized_teacher_id(current_user, target_school_id)
    requests = await get_join_requests_for_school(target_school_id, request_status)
    if access.class_ids is None:
        return requests
    return [req for req in requests if req.classId in access.class_ids]


@router.get("/class/{class_id}", response_model=list[JoinRequestResponse])
async def get_class_join_requests(
    class_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    request_status: Annotated[
        JoinRequestStatus, Query(alias="status")
    ] = JoinRequestStatus.PENDING,
):
    school_class = await get_school_class_by_id(class_id)
    if not school_class:
        raise HTTPException(status_code=404, detail="Class not found")
    await _get_authorized_teacher_id(
        current_user, school_class.schoolId, class_id=school_class.id
    )
    return await get_join_requests_for_class(class_id, request_status)


@router.patch("/{request_id}", response_model=JoinRequestResponse)
async def decide_request(
    request_id: str,
    decision: JoinRequestDecision,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    request = await get_join_request_by_id(request_id)
    if not request:
        raise HTTPException(status_code=404, detail="Join request not found")

    teacher_id = await _get_authorized_teacher_id(
        current_user, request.schoolClass.schoolId, class_id=request.schoolClass.id
    )
    try:
        updated = await decide_join_request(
            request_id=request_id,
            decision=JoinRequestStatus(decision.status),
            decided_by_user_id=teacher_id,
            roll_no=decision.rollNo,
            auto_roll_no=decision.autoRollNo,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(
            status_code=409, detail="Only pending requests can be decided."
        )

    action = (
        AuditAction.STUDENT_JOIN_REQUEST_APPROVED
        if decision.status == JoinRequestStatus.APPROVED
        else AuditAction.STUDENT_JOIN_REQUEST_REJECTED
    )
    await record_audit_event(
        action=action,
        resource_type=AuditResourceType.JOIN_REQUEST,
        resource_id=request_id,
        metadata={
            "status": decision.status,
            "studentUserId": getattr(request, "studentUserId", None),
            "classId": getattr(request, "classId", None),
            "rollNo": decision.rollNo,
        },
    )

    return updated
