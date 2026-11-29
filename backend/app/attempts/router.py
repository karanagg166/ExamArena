from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

import app.attempts.crud as crud
from app.api.deps import enforce_rbac_permission, get_current_user
from app.attempts.proctoring import record_violation
from app.attempts.redaction import redact_attempt_for_student
from app.attempts.schemas import (
    ProctoringViolationRequest,
    StudentExamCreate,
    StudentExamDraftResponse,
    StudentExamDraftUpdate,
    StudentExamResponse,
    StudentExamSubmit,
)
from app.core import authz
from app.core.models import Role
from app.users.schemas import UserResponse

router = APIRouter(prefix="/api/v1/attempts", tags=["attempts"])


@router.post(
    "/start", response_model=StudentExamResponse, status_code=status.HTTP_201_CREATED
)
async def start_exam(
    attempt_data: StudentExamCreate,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    enforce_rbac_permission(
        current_user.role,
        "attempts",
        "start",
        "Only students can start exams",
    )
    try:
        # The audit event is written inside the attempt's transaction.
        res = await crud.start_exam_attempt(attempt_data, current_user.id)
        return redact_attempt_for_student(
            res, is_results_released=res.isResultsReleased
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.get("/{attempt_id}", response_model=StudentExamResponse)
async def get_attempt(
    attempt_id: str, current_user: Annotated[UserResponse, Depends(get_current_user)]
):
    attempt = await crud.get_attempt_by_id(attempt_id)
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found")

    # attempt#view = the owning student, or anyone who can manage the exam.
    allowed = await authz.check("attempt", attempt.id, "view", current_user.id)
    if current_user.role == Role.STUDENT:
        if not allowed:
            raise HTTPException(status_code=404, detail="Attempt not found")
        return redact_attempt_for_student(
            attempt, is_results_released=attempt.isResultsReleased
        )
    if current_user.role not in (Role.ADMIN, Role.TEACHER, Role.PRINCIPAL):
        raise HTTPException(status_code=403, detail="Only students can view attempts")
    if not allowed:
        raise HTTPException(status_code=403, detail="Access denied to this attempt.")
    return attempt


@router.post("/submit", response_model=StudentExamResponse)
async def submit_exam(
    submit_data: StudentExamSubmit,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    enforce_rbac_permission(
        current_user.role,
        "attempts",
        "submit",
        "Only students can submit exams",
    )
    try:
        res = await crud.submit_exam_attempt(submit_data, current_user.id)
        return redact_attempt_for_student(
            res, is_results_released=res.isResultsReleased
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/{attempt_id}/proctoring-violation", status_code=status.HTTP_200_OK)
async def log_proctoring_violation(
    attempt_id: str,
    payload: ProctoringViolationRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Log a proctoring violation (e.g. tab switch, fullscreen exit) to the persistent audit log."""
    attempt = await crud.get_attempt_by_id(attempt_id)
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found")

    if not await authz.check("attempt", attempt.id, "view", current_user.id):
        raise HTTPException(status_code=403, detail="Access denied to this attempt.")

    result = await record_violation(
        attempt.id,
        current_user.id,
        payload,
        enforce_auto_submit=current_user.role == Role.STUDENT,
    )
    return {
        "message": "Proctoring violation recorded",
        "attemptId": attempt.id,
        "warningCount": result.warning_count,
        "autoSubmitted": result.auto_submitted,
    }


@router.put("/{attempt_id}/draft", response_model=StudentExamDraftResponse)
async def update_attempt_draft(
    attempt_id: str,
    draft_data: StudentExamDraftUpdate,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Save in-progress draft answers for an active exam attempt."""
    if current_user.role != Role.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only students can save exam drafts",
        )
    try:
        return await crud.save_attempt_draft(
            attempt_id=attempt_id,
            draft_data=draft_data,
            user_id=current_user.id,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)
        ) from e

