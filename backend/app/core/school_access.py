"""Current database grants for private school records and class resources."""

from dataclasses import dataclass

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import authz
from app.core.models import Role, User
from app.users.schemas import UserResponse


@dataclass(frozen=True)
class SchoolAccess:
    school_id: str
    # None means all classes in this school; an empty tuple grants no classes.
    class_ids: tuple[str, ...] | None

    def permits(self, school_id: str, class_id: str) -> bool:
        return self.school_id == school_id and (
            self.class_ids is None or class_id in self.class_ids
        )


STAFF_ROLES = (Role.TEACHER, Role.PRINCIPAL, Role.ADMIN)


async def resolve_staff_access(
    user: UserResponse, session: AsyncSession
) -> SchoolAccess:
    """Resolve live assignments, never token claims or cached ORM relationships.

    Backed by the ReBAC engine: ``school#administer`` (owner principal,
    appointed principal, school-affiliated admin) grants every class;
    otherwise a ``school#faculty`` teacher gets ``class#staff_access`` classes.
    """
    role = await session.scalar(select(User.role).where(User.id == user.id))
    if role is None or role != user.role or role not in STAFF_ROLES:
        raise HTTPException(403, "An active school staff affiliation is required.")
    az = authz.authorizer(session)
    subject = authz.user(user.id)
    # Every school#administer relation is role-gated to PRINCIPAL/ADMIN and
    # faculty/class relations to TEACHER, so only the matching branch can
    # grant anything; skipping the other saves its queries.
    if role != Role.TEACHER:
        administered = await az.lookup_resources("school", "administer", subject)
        if administered:
            return SchoolAccess(sorted(administered)[0], None)
        if role == Role.PRINCIPAL:
            raise HTTPException(403, "Principal school authority is required.")
        raise HTTPException(403, "An active school staff affiliation is required.")
    schools = await az.lookup_resources("school", "faculty", subject)
    if not schools:
        raise HTTPException(403, "An active school staff affiliation is required.")
    # class#staff_access for a TEACHER reduces to its direct relations
    # (school->administer is empty for this role, see above).
    classes = await az.lookup_resources(
        "class", "homeroom_teacher", subject
    ) | await az.lookup_resources("class", "assigned_teacher", subject)
    return SchoolAccess(sorted(schools)[0], tuple(sorted(classes)))


async def require_staff_class(
    user: UserResponse, school_id: str, class_id: str, session: AsyncSession
) -> None:
    access = await resolve_staff_access(user, session)
    if not access.permits(school_id, class_id):
        raise HTTPException(403, "Access requires authority for this school and class.")


async def require_school_admin(
    user: UserResponse, school_id: str, session: AsyncSession
) -> None:
    """Allow platform admins, or principals with live authority over this school."""
    if user.role == Role.ADMIN:
        return
    if user.role != Role.PRINCIPAL:
        raise HTTPException(403, "Only the school's principal can manage this school.")
    await resolve_staff_access(user, session)  # role/affiliation errors first
    if not await authz.check("school", school_id, "manage", user.id, session):
        raise HTTPException(403, "Principal authority for this school is required.")
