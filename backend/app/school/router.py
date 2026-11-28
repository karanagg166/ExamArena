import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

import app.core.database as db
from app.api.deps import enforce_rbac_permission, get_current_user
from app.audit.actions import AuditAction, AuditResourceType
from app.audit.service import record_audit_event
from app.core.models import Role
from app.core.school_access import require_school_admin
from app.principals.crud import (
    create_principal,
    get_principal_by_teacher_id,
    update_principal,
)
from app.principals.schemas import PrincipalUpdate
from app.school import crud
from app.school.schemas import (
    SchoolCreateRequest,
    SchoolFilterParams,
    SchoolResponse,
    SchoolType,
    SchoolUpdateRequest,
)
from app.school_class.crud import get_school_classes_by_school_id
from app.teachers.crud import get_teacher_by_user_id
from app.users.schemas import UserResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/schools", tags=["school"])


@router.get("/my-school", response_model=SchoolResponse)
@router.get("/me", response_model=SchoolResponse)
async def get_current_user_school(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
) -> SchoolResponse:
    school = await crud.get_school_by_user_id(current_user.id)
    logger.debug("Current school: %s", school)

    if not school:
        raise HTTPException(status_code=404, detail="School profile not found.")

    return school


@router.post("", response_model=SchoolResponse, status_code=status.HTTP_201_CREATED)
async def create_school(
    school_data: SchoolCreateRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Create a school for the authenticated user."""
    enforce_rbac_permission(
        current_user.role,
        "school",
        "create",
        "Only principals or admins can create schools.",
    )
    existing_school = await crud.get_school_by_user_id(current_user.id)
    if existing_school:
        raise HTTPException(status_code=400, detail="User already manages a school.")

    school = await crud.create_school(school_data, current_user.id)

    teacher = await get_teacher_by_user_id(current_user.id)
    if teacher:
        principal = await get_principal_by_teacher_id(teacher.id)
        if not principal:
            await create_principal(teacher.id, experience=0, school_id=school.id)
        elif principal.schoolId != school.id:
            await update_principal(
                teacher.id,
                PrincipalUpdate(schoolId=school.id),
            )
        from app.teachers.crud import join_school

        await join_school(current_user.id, school.id)

    await record_audit_event(
        action=AuditAction.SCHOOL_CREATED,
        resource_type=AuditResourceType.SCHOOL,
        resource_id=school.id,
        metadata={"name": school.name, "city": school.city, "state": school.state},
    )
    return school


@router.get("/profile", response_model=SchoolResponse)
async def get_my_school_profile(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Get the current user's school."""
    return await get_current_user_school(current_user)


@router.patch("/profile", response_model=SchoolResponse)
async def update_my_school_profile(
    school_data: SchoolUpdateRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Update the current user's school (its principal or a platform admin only)."""
    school = await get_current_user_school(current_user)
    is_owner = school.createdBy == current_user.id and current_user.role in (
        Role.PRINCIPAL,
        Role.ADMIN,
    )
    if not is_owner:
        async with db.get_session() as session:
            await require_school_admin(current_user, school.id, session)
    updated_school = await crud.update_school(school.id, school_data)
    if not updated_school:
        raise HTTPException(status_code=500, detail="Failed to update school.")

    await record_audit_event(
        action=AuditAction.SCHOOL_UPDATED,
        resource_type=AuditResourceType.SCHOOL,
        resource_id=school.id,
        metadata=school_data.model_dump(exclude_unset=True),
    )

    return updated_school


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
@router.delete("/profile", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_school_profile(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Delete the current user's school. Only its owner or a platform admin may."""
    school = await get_current_user_school(current_user)
    if current_user.role != Role.ADMIN and (
        current_user.role != Role.PRINCIPAL or school.createdBy != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the school's owner can delete the school.",
        )
    await crud.delete_school(school.id)
    await record_audit_event(
        action=AuditAction.SCHOOL_DELETED,
        resource_type=AuditResourceType.SCHOOL,
        resource_id=school.id,
    )
    return None


@router.get("", response_model=list[SchoolResponse])
async def fetch_schools(
    name: Annotated[str | None, Query()] = None,
    city: Annotated[str | None, Query()] = None,
    state: Annotated[str | None, Query()] = None,
    country: Annotated[str | None, Query()] = None,
    pincode: Annotated[str | None, Query()] = None,
    school_code: Annotated[str | None, Query(alias="schoolCode")] = None,
    school_type: Annotated[SchoolType | None, Query(alias="schoolType")] = None,
    email: Annotated[str | None, Query()] = None,
    website: Annotated[str | None, Query()] = None,
):
    filters = SchoolFilterParams(
        name=name,
        city=city,
        state=state,
        country=country,
        pincode=pincode,
        school_code=school_code,
        school_type=school_type,
        email=email,
        website=website,
    )
    return await crud.get_schools(filters)


@router.get("/search", response_model=SchoolResponse)
async def search_school_by_name(
    name: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Find a school by exact name."""
    del current_user
    school = await crud.get_school_by_name(name)
    if not school:
        raise HTTPException(status_code=404, detail="School not found with that name.")

    return school


@router.get("/code/{code}", response_model=SchoolResponse)
async def get_school_by_join_code(
    code: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Look up a school by join code."""
    del current_user
    school = await crud.get_school_by_code(code)
    if not school:
        raise HTTPException(status_code=404, detail="Invalid school code.")

    return school


@router.get("/{school_id}", response_model=SchoolResponse)
async def get_school_by_id(
    school_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    logger.debug("Fetching school with ID: %s", school_id)
    """Get a school by database ID."""
    del current_user
    school = await crud.get_school_by_id(school_id)
    if not school:
        raise HTTPException(status_code=404, detail="School not found.")

    return school


@router.get("/{school_id}/classes", response_model=list[dict[str, Any]])
async def get_classes_for_school(
    school_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Get classes of a school, with the same scoping as /classes/school/{id}.

    Class rows carry join codes, so outsiders must not enumerate them.
    """
    from app.school_class.router import get_classes_for_school as scoped_classes

    school = await crud.get_school_by_id(school_id)
    if not school:
        raise HTTPException(status_code=404, detail="School not found.")

    classes = await scoped_classes(school_id, current_user)
    return [c.model_dump() if hasattr(c, "model_dump") else c for c in classes]
