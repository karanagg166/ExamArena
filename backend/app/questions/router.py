import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

import app.exams.crud as exam_crud
import app.questions.crud as crud
from app.api.deps import enforce_rbac_permission, get_current_user
from app.audit.actions import AuditAction, AuditResourceType
from app.audit.service import record_audit_event
from app.core.database import get_db
from app.core.models import QuestionType, Role
from app.core.school_access import resolve_staff_access
from app.exams.permissions import can_manage_exam
from app.questions import bank
from app.questions.bank import BANK_MAX_PAGE_SIZE
from app.questions.schemas import (
    QuestionBankCopyRequest,
    QuestionBankItem,
    QuestionCreateRequest,
    QuestionDifficulty,
    QuestionResponse,
    QuestionUpdateRequest,
)
from app.sections.crud import get_section_by_id
from app.teachers.crud import get_teacher_by_user_id
from app.users.schemas import UserResponse

router = APIRouter(prefix="/api/v1/questions", tags=["questions"])
logger = logging.getLogger(__name__)


async def _require_teacher(current_user: UserResponse):
    """Ensure the current user is authorized to manage questions via Casbin."""
    enforce_rbac_permission(
        current_user.role,
        "questions",
        "create",
        "Only teachers can manage questions",
    )
    if current_user.role == Role.ADMIN:
        return None
    teacher = await get_teacher_by_user_id(current_user.id)
    if not teacher:
        raise HTTPException(status_code=403, detail="Teacher profile not found")
    return teacher


async def _require_exam_manager(current_user: UserResponse, exam_id: str) -> None:
    teacher = await _require_teacher(current_user)
    exam = await exam_crud.get_exam_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    if not can_manage_exam(current_user, teacher, exam):
        raise HTTPException(
            status_code=403, detail="Not authorized to manage this exam"
        )


async def _bank_scope(
    current_user: UserResponse, session: AsyncSession
) -> tuple[str | None, str | None]:
    """(teacher_id, school_id) whose exams form the caller's question bank."""
    teacher = await _require_teacher(current_user)
    if current_user.role == Role.ADMIN:
        return None, None
    if current_user.role == Role.PRINCIPAL:
        return None, (await resolve_staff_access(current_user, session)).school_id
    return teacher.id, None


@router.get("/bank", response_model=list[QuestionBankItem])
async def list_question_bank(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
    difficulty: QuestionDifficulty | None = None,
    category: str | None = None,
    question_type: Annotated[QuestionType | None, Query(alias="questionType")] = None,
    search: str | None = None,
    limit: Annotated[int, Query(ge=1, le=BANK_MAX_PAGE_SIZE)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """Browse reusable questions from exams the caller manages, with filters."""
    teacher_id, school_id = await _bank_scope(current_user, session)
    return await bank.list_bank_questions(
        session,
        teacher_id=teacher_id,
        school_id=school_id,
        difficulty=difficulty,
        category=category,
        question_type=question_type,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/bank/categories", response_model=list[str])
async def list_question_bank_categories(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
):
    """Distinct category labels in the caller's question bank."""
    teacher_id, school_id = await _bank_scope(current_user, session)
    return await bank.list_bank_categories(
        session, teacher_id=teacher_id, school_id=school_id
    )


@router.post(
    "/bank/copy",
    response_model=list[QuestionResponse],
    status_code=status.HTTP_201_CREATED,
)
async def copy_from_question_bank(
    payload: QuestionBankCopyRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
):
    """Copy bank questions (with their answer keys) into an exam you manage."""
    await _require_exam_manager(current_user, payload.examId)
    teacher_id, school_id = await _bank_scope(current_user, session)
    try:
        copied = await bank.copy_bank_questions(
            session,
            question_ids=payload.questionIds,
            target_exam_id=payload.examId,
            section=payload.section,
            teacher_id=teacher_id,
            school_id=school_id,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=409, detail="Question numbers conflict; please retry."
        ) from exc
    await record_audit_event(
        action=AuditAction.QUESTION_CREATED,
        resource_type=AuditResourceType.QUESTION,
        resource_id=payload.examId,
        metadata={"copiedFromBank": len(copied), "examId": payload.examId},
    )
    return copied


@router.post("", response_model=QuestionResponse, status_code=status.HTTP_201_CREATED)
async def add_new_question(
    question_data: QuestionCreateRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Add a question to an exam. Teachers only."""
    if not question_data.examId:
        raise HTTPException(
            status_code=400, detail="examId is required to create a question"
        )
    await _require_exam_manager(current_user, question_data.examId)
    if question_data.sectionId:
        section = await get_section_by_id(question_data.sectionId)
        if not section or section.examId != question_data.examId:
            raise HTTPException(
                status_code=422, detail="sectionId does not belong to this exam"
            )
    try:
        q = await crud.create_question(question_data)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="A question with this number already exists in this section.",
        ) from exc
    await record_audit_event(
        action=AuditAction.QUESTION_CREATED,
        resource_type=AuditResourceType.QUESTION,
        resource_id=q.id,
        metadata={
            "examId": question_data.examId,
            "questionType": str(question_data.questionType),
        },
    )
    return q


@router.patch("/{question_id}", response_model=QuestionResponse)
async def patch_question(
    question_id: str,
    update_data: QuestionUpdateRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Update a question. Teachers only."""
    question = await crud.get_question_by_id(question_id)
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    if not question.examId:
        raise HTTPException(status_code=409, detail="Question is not linked to an exam")
    await _require_exam_manager(current_user, question.examId)
    try:
        updated = await crud.update_question(question_id, update_data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="A question with this number already exists in this section.",
        ) from exc
    await record_audit_event(
        action=AuditAction.QUESTION_UPDATED,
        resource_type=AuditResourceType.QUESTION,
        resource_id=question_id,
        metadata={"fields": sorted(update_data.model_fields_set)},
    )
    return updated


@router.delete("/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_question(
    question_id: str, current_user: Annotated[UserResponse, Depends(get_current_user)]
):
    """Delete a question. Teachers only."""
    question = await crud.get_question_by_id(question_id)
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    if not question.examId:
        raise HTTPException(status_code=409, detail="Question is not linked to an exam")
    await _require_exam_manager(current_user, question.examId)
    await crud.delete_question(question_id)
    await record_audit_event(
        action=AuditAction.QUESTION_DELETED,
        resource_type=AuditResourceType.QUESTION,
        resource_id=question_id,
        metadata={"examId": question.examId},
    )
    return None
