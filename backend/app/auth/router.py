from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, status
from fastapi.responses import Response
from jose import jwt

from app.api.deps import get_current_user
from app.audit.actions import AuditAction, AuditResourceType
from app.audit.context import get_current_client_ip
from app.audit.service import record_audit_event
from app.core.config import settings
from app.core.rate_limit import (
    login_failures_per_account,
    login_failures_per_client,
    raise_if_limited,
    signups_per_client,
)
from app.core.security import create_access_token, verify_password_async
from app.users.crud import (
    change_user_password as crud_change_password,
)
from app.users.crud import (
    create_user as crud_create_user,
)
from app.users.crud import (
    get_user_by_email,
    update_user,
)
from app.users.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    UserRequest,
    UserResponse,
    UserUpdate,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/signup", response_model=UserResponse)
async def signup(user_data: UserRequest, response: Response):
    """
    Register new user
    - Creates account
    - Returns JWT in secure HttpOnly cookie
    """
    client_ip = get_current_client_ip() or "unknown"
    await raise_if_limited(
        signups_per_client,
        client_ip,
        "Too many sign-up attempts from this network. Please try again later.",
    )
    await signups_per_client.hit(client_ip)

    # Check if user already exists
    existing_user = await get_user_by_email(user_data.email)
    if existing_user:
        await record_audit_event(
            action=AuditAction.AUTH_SIGNUP,
            resource_type=AuditResourceType.USER,
            status="FAILURE",
            metadata={"reason": "EMAIL_ALREADY_REGISTERED", "email": user_data.email},
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered"
        )

    # Create new user
    new_user = await crud_create_user(user_data)

    # Record persistent audit event
    await record_audit_event(
        action=AuditAction.AUTH_SIGNUP,
        resource_type=AuditResourceType.USER,
        resource_id=new_user.id,
        actor_id=new_user.id,
        actor_email=new_user.email,
        actor_role=new_user.role,
        status="SUCCESS",
        metadata={"role": new_user.role, "name": new_user.name},
    )

    # Generate token
    access_token = create_access_token(new_user.id)
    # Set cookie
    is_production = settings.ENVIRONMENT == "production"
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=is_production,
        samesite="none" if is_production else "lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )

    return new_user


@router.post("/login", response_model=UserResponse)
async def login(credentials: LoginRequest, response: Response):
    """
    Login with email and password
    - Returns JWT in secure HttpOnly cookie
    """
    email_key = credentials.email.strip().lower()
    client_key = f"{get_current_client_ip() or 'unknown'}|{email_key}"
    limited_detail = "Too many failed login attempts. Please try again later."
    await raise_if_limited(login_failures_per_client, client_key, limited_detail)
    await raise_if_limited(login_failures_per_account, email_key, limited_detail)

    # Find user
    user = await get_user_by_email(credentials.email)
    if not user:
        await record_audit_event(
            action=AuditAction.AUTH_LOGIN_FAILED,
            resource_type=AuditResourceType.AUTH,
            status="FAILURE",
            metadata={"reason": "INVALID_EMAIL", "email": credentials.email},
        )
        await login_failures_per_client.hit(client_key)
        await login_failures_per_account.hit(email_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not await verify_password_async(credentials.password, user.password):
        await record_audit_event(
            action=AuditAction.AUTH_LOGIN_FAILED,
            resource_type=AuditResourceType.AUTH,
            resource_id=user.id,
            actor_id=user.id,
            actor_email=user.email,
            actor_role=user.role,
            status="FAILURE",
            metadata={"reason": "INVALID_PASSWORD"},
        )
        await login_failures_per_client.hit(client_key)
        await login_failures_per_account.hit(email_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Generate token
    await login_failures_per_client.reset(client_key)
    access_token = create_access_token(user.id)

    # Record persistent audit event
    await record_audit_event(
        action=AuditAction.AUTH_LOGIN_SUCCESS,
        resource_type=AuditResourceType.AUTH,
        resource_id=user.id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        status="SUCCESS",
        metadata={"role": user.role},
    )

    is_production = settings.ENVIRONMENT == "production"
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=is_production,
        samesite="none" if is_production else "lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )

    return user


@router.post("/logout")
async def logout(
    response: Response,
    access_token: Annotated[str | None, Cookie()] = None,
    authorization: Annotated[str | None, Header()] = None,
):
    """Logout - blacklists token jti and clears token cookie"""
    token = access_token
    if not token and authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1].strip()

    if token:
        from datetime import UTC, datetime

        from app.auth.token_blacklist import (
            TokenBlacklistUnavailableError,
            blacklist_token,
        )
        from app.core.security import decode_token_claims

        claims = decode_token_claims(token)
        if claims and claims.get("jti"):
            exp = claims.get("exp")
            if exp:
                now = datetime.now(UTC).timestamp()
                remaining = max(1, int(exp - now))
            else:
                remaining = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
            try:
                await blacklist_token(claims["jti"], remaining)
            except TokenBlacklistUnavailableError as exc:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Authentication service temporarily unavailable",
                ) from exc

    await record_audit_event(
        action=AuditAction.AUTH_LOGOUT,
        resource_type=AuditResourceType.AUTH,
        status="SUCCESS",
    )
    is_production = settings.ENVIRONMENT == "production"
    response.delete_cookie(
        key="access_token",
        path="/",
        httponly=True,
        secure=is_production,
        samesite="none" if is_production else "lax",
    )
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Get current authenticated user"""
    return current_user


@router.put("/me", response_model=UserResponse)
async def update_current_user_info(
    user_data: UserUpdate,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Update current authenticated user"""
    try:
        updated = await update_user(current_user.id, user_data)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    await record_audit_event(
        action=AuditAction.USER_PROFILE_UPDATED,
        resource_type=AuditResourceType.USER,
        resource_id=current_user.id,
        actor_id=current_user.id,
        actor_email=current_user.email,
        actor_role=current_user.role,
        status="SUCCESS",
    )
    return updated


@router.post("/change-password")
async def change_password(
    body: ChangePasswordRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """Change current user password"""
    await crud_change_password(
        user_id=current_user.id,
        current_password=body.currentPassword,
        new_password=body.newPassword,
    )
    await record_audit_event(
        action=AuditAction.AUTH_PASSWORD_CHANGED,
        resource_type=AuditResourceType.USER,
        resource_id=current_user.id,
        actor_id=current_user.id,
        actor_email=current_user.email,
        actor_role=current_user.role,
        status="SUCCESS",
    )
    return {"message": "Password changed successfully"}


STREAM_TOKEN_TTL = timedelta(hours=1)


@router.get("/stream-token")
async def get_stream_token(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
):
    """
    Generate GetStream secure user token for Stream Chat
    """
    if not settings.STREAM_API_SECRET:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stream API Secret not configured in backend Settings.",
        )

    # Short-lived: a token without ``exp`` let anyone who copied it act as this
    # user in chat forever. The client fetches a new one through its token
    # provider when Stream reports this one expired.
    now = datetime.now(UTC)
    payload = {
        "user_id": current_user.id,
        "iat": int(now.timestamp()),
        "exp": int((now + STREAM_TOKEN_TTL).timestamp()),
    }

    token = jwt.encode(payload, settings.STREAM_API_SECRET, algorithm="HS256")

    return {
        "token": token,
        "apiKey": settings.STREAM_API_KEY,
        "appId": settings.STREAM_APP_ID,
    }
