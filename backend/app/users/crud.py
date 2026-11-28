from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import app.core.database as db
from app.core.models import User
from app.core.security import hash_password_async, verify_password_async
from app.users.schemas import UserRequest, UserUpdate


async def get_user_by_email(
    email: str, session: AsyncSession | None = None
) -> User | None:
    """Retrieve a user by their email address."""
    if session:
        result = await session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()
    async with db.get_session() as session:
        result = await session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()


async def get_user_by_id(
    user_id: str, session: AsyncSession | None = None
) -> User | None:
    """Retrieve a user by their unique database ID."""
    if session:
        result = await session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()
    async with db.get_session() as session:
        result = await session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()


async def create_user(
    user_data: UserRequest, session: AsyncSession | None = None
) -> User:
    """
    Creates ONLY the base User account.
    Role-specific profiles (Student, Teacher) must be created in a later step.
    """
    hashed_password = await hash_password_async(user_data.password)
    data_dict = user_data.model_dump(exclude={"password", "role"})
    data_dict["password"] = hashed_password
    data_dict["role"] = user_data.role.value

    async def _do_create(s: AsyncSession):
        user = User(**data_dict)
        s.add(user)
        await s.commit()
        await s.refresh(user)
        return user

    if session:
        return await _do_create(session)
    async with db.get_session() as s:
        return await _do_create(s)


async def ensure_email_available(s: AsyncSession, user_id: str, email: str) -> None:
    """Raise ValueError when another account already uses this email."""
    existing = await s.scalar(
        select(User.id).where(User.email == email, User.id != user_id)
    )
    if existing:
        raise ValueError("Email already in use")


async def update_user(
    user_id: str, user_data: UserUpdate, session: AsyncSession | None = None
) -> User | None:
    """Safely updates only the fields the user provided."""
    update_dict = user_data.model_dump(exclude_unset=True)
    update_dict.pop("role", None)
    update_dict.pop("password", None)

    async def _do_update(s: AsyncSession):
        user = (
            await s.execute(select(User).where(User.id == user_id))
        ).scalar_one_or_none()
        if not user:
            return None
        new_email = update_dict.get("email")
        if new_email and new_email != user.email:
            existing = (
                await s.execute(
                    select(User).where(User.email == new_email, User.id != user_id)
                )
            ).scalar_one_or_none()
            if existing:
                raise ValueError("Email already in use")
        if update_dict:
            for key, value in update_dict.items():
                setattr(user, key, value)
            await s.commit()
            await s.refresh(user)
        return user

    if session:
        return await _do_update(session)
    async with db.get_session() as s:
        return await _do_update(s)


async def change_user_password(
    user_id: str,
    current_password: str,
    new_password: str,
    session: AsyncSession | None = None,
) -> bool:
    """Changes the password for a specified user after verifying current password."""
    if len(new_password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be at least 6 characters long",
        )

    async def _do_change(s: AsyncSession):
        user = (
            await s.execute(select(User).where(User.id == user_id))
        ).scalar_one_or_none()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )
        if not await verify_password_async(current_password, user.password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Incorrect current password",
            )

        user.password = await hash_password_async(new_password)
        await s.commit()
        return True

    if session:
        return await _do_change(session)
    async with db.get_session() as s:
        return await _do_change(s)
