from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_staff_teacher, get_current_user
from app.audit.actions import AuditAction, AuditResourceType
from app.audit.service import record_audit_event
from app.core.models import JoinRequestStatus, Role
from app.principals.crud import get_principal_by_teacher_id
from app.teacher_requests import crud
from app.teacher_requests.schemas import (
    TeacherAssignClassesRequest,
    TeacherAssignClassesResponse,
    TeacherClassJoinRequestCreate,
    TeacherClassJoinRequestDecision,
    TeacherClassJoinRequestResponse,
    TeacherSchoolJoinRequestCreate,
    TeacherSchoolJoinRequestDecision,
    TeacherSchoolJoinRequestResponse,
)
from app.teachers.crud import get_teacher_by_user_id
from app.users.schemas import UserResponse

router = APIRouter(prefix="/api/v1/teacher-requests", tags=["teacher-requests"])


# ─── TEACHER CLASS REQUESTS ───────────────────────────────────────────────────


@router.post(
    "",
    response_model=TeacherClassJoinRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_teacher_class_request(
    payload: TeacherClassJoinRequestCreate,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Teacher requests to teach a class in their school"""
    teacher = await get_current_staff_teacher(current_user)
    try:
        req = await crud.create_teacher_class_request(teacher.id, payload)
        await record_audit_event(
            action=AuditAction.TEACHER_REQUEST_SUBMITTED,
            resource_type=AuditResourceType.TEACHER_REQUEST,
            resource_id=req.id,
            metadata={"classId": payload.classId, "subject": payload.subject},
        )
        return req
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc


@router.get(
    "/me",
    response_model=list[TeacherClassJoinRequestResponse],
)
async def list_my_teacher_class_requests(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Teacher views their own class join requests"""
    teacher = await get_current_staff_teacher(current_user)
    return await crud.get_teacher_requests_for_teacher(teacher.id)


async def _verify_principal_access(current_user: UserResponse, school_id: str) -> None:
    if current_user.role not in (Role.PRINCIPAL, Role.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only school principals or admins can view/manage teacher requests.",
        )
    if current_user.role == Role.ADMIN:
        return

    # 1. Check if user created or manages this school directly
    from app.school.crud import get_school_by_user_id

    user_school = await get_school_by_user_id(current_user.id)
    if user_school and user_school.id == school_id:
        return

    # 2. Check via Teacher/Principal tables
    teacher = await get_teacher_by_user_id(current_user.id)
    if teacher:
        principal = await get_principal_by_teacher_id(teacher.id)
        if principal and principal.schoolId == school_id:
            return
        if teacher.schoolId == school_id:
            return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied for this school.",
    )


# ─── TEACHER SCHOOL JOIN REQUESTS ─────────────────────────────────────────────


@router.post(
    "/school",
    response_model=TeacherSchoolJoinRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_teacher_school_request(
    payload: TeacherSchoolJoinRequestCreate,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Teacher requests to join a school (requires Principal approval)"""
    if current_user.role != Role.TEACHER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers can submit school join requests.",
        )
    teacher = await get_teacher_by_user_id(current_user.id)
    if not teacher:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Teacher profile not found. Please complete profile setup first.",
        )

    try:
        req = await crud.create_teacher_school_request(teacher.id, payload.schoolId)
        await record_audit_event(
            action=AuditAction.TEACHER_REQUEST_SUBMITTED,
            resource_type=AuditResourceType.TEACHER_REQUEST,
            resource_id=req.id,
            metadata={"schoolId": payload.schoolId},
        )
        return req
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc


@router.get(
    "/school/me",
    response_model=list[TeacherSchoolJoinRequestResponse],
)
async def list_my_teacher_school_requests(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Teacher views their own school join requests"""
    teacher = await get_teacher_by_user_id(current_user.id)
    if not teacher:
        return []
    return await crud.get_teacher_school_requests_for_teacher(teacher.id)


@router.get(
    "/school/{school_id}",
    response_model=list[TeacherClassJoinRequestResponse],
)
async def list_school_teacher_requests(
    school_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    status_filter: JoinRequestStatus | None = None,
):
    """Principal lists teacher class join requests for their school"""
    await _verify_principal_access(current_user, school_id)
    return await crud.get_teacher_requests_by_school(school_id, status_filter)


@router.patch(
    "/{request_id}",
    response_model=TeacherClassJoinRequestResponse,
)
async def decide_teacher_class_request(
    request_id: str,
    decision: TeacherClassJoinRequestDecision,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Principal approves or rejects a teacher class join request"""
    school_id = await crud.get_teacher_class_request_school_id(request_id)
    if not school_id:
        raise HTTPException(status_code=404, detail="Join request not found")
    await _verify_principal_access(current_user, school_id)

    try:
        res = await crud.decide_teacher_class_request(
            request_id=request_id,
            decision_status=decision.status,
            decided_by_user_name=current_user.name,
        )
        action = (
            AuditAction.TEACHER_REQUEST_APPROVED
            if decision.status == "APPROVED"
            else AuditAction.TEACHER_REQUEST_REJECTED
        )
        await record_audit_event(
            action=action,
            resource_type=AuditResourceType.TEACHER_REQUEST,
            resource_id=request_id,
            metadata={"status": decision.status},
        )
        return res
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc


@router.get(
    "/school-requests/{school_id}",
    response_model=list[TeacherSchoolJoinRequestResponse],
)
async def list_school_teacher_join_requests(
    school_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    status_filter: JoinRequestStatus | None = None,
):
    """Principal lists teacher school join requests for their school"""
    await _verify_principal_access(current_user, school_id)
    return await crud.get_teacher_school_requests_for_school(school_id, status_filter)


@router.patch(
    "/school-requests/{request_id}",
    response_model=TeacherSchoolJoinRequestResponse,
)
async def decide_teacher_school_request(
    request_id: str,
    decision: TeacherSchoolJoinRequestDecision,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Principal approves or rejects a teacher school join request"""
    school_id = await crud.get_teacher_school_request_school_id(request_id)
    if not school_id:
        raise HTTPException(status_code=404, detail="School join request not found")
    await _verify_principal_access(current_user, school_id)

    try:
        res = await crud.decide_teacher_school_request(
            request_id=request_id,
            decision_status=decision.status,
            decided_by_user_name=current_user.name,
        )
        action = (
            AuditAction.TEACHER_REQUEST_APPROVED
            if decision.status == "APPROVED"
            else AuditAction.TEACHER_REQUEST_REJECTED
        )
        await record_audit_event(
            action=action,
            resource_type=AuditResourceType.TEACHER_REQUEST,
            resource_id=request_id,
            metadata={"status": decision.status},
        )
        return res
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc


# ─── MULTI-CLASS ASSIGNMENT BY PRINCIPAL ──────────────────────────────────────


@router.post(
    "/assign-classes",
    response_model=TeacherAssignClassesResponse,
)
async def assign_classes_to_teacher(
    payload: TeacherAssignClassesRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Principal assigns multiple classes to a teacher in their school"""
    if current_user.role not in (Role.PRINCIPAL, Role.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only school principals or admins can assign classes to teachers.",
        )

    teacher = await get_teacher_by_user_id(current_user.id)
    if not teacher:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Principal staff profile not found.",
        )
    principal = await get_principal_by_teacher_id(teacher.id)
    if not principal or not principal.schoolId:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Principal does not have an active school.",
        )

    try:
        res = await crud.assign_multiple_classes_to_teacher(
            school_id=principal.schoolId,
            teacher_id=payload.teacherId,
            class_ids=payload.classIds,
            subject=payload.subject,
        )
        await record_audit_event(
            action=AuditAction.TEACHER_CLASS_ASSIGNED,
            resource_type=AuditResourceType.TEACHER_CLASS,
            metadata={
                "teacherId": payload.teacherId,
                "classIds": payload.classIds,
                "subject": payload.subject,
            },
        )
        return res
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
