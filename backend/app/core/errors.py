"""Error taxonomy: domain errors carry a stable code and an HTTP mapping.

Domain code raises ``AppError`` subclasses instead of ``HTTPException`` (which
couples services to the web layer) or bare ``ValueError`` (which every router
maps to 400, losing 403/404/409/429 semantics). One handler renders them as::

    {"detail": "<human message>", "code": "<STABLE_CODE>"}

``detail`` keeps the shape existing clients already parse.

Legacy ``ValueError`` -> 400 handling in routers stays valid: every subclass
here that is a client error also subclasses ``ValueError`` so old ``except
ValueError`` blocks keep working until each router is migrated.
"""

from __future__ import annotations

import logging

from fastapi import Request
from fastapi.responses import JSONResponse

logger = logging.getLogger("exam_arena.errors")


class AppError(Exception):
    status_code = 500
    code = "INTERNAL_ERROR"

    def __init__(
        self,
        detail: str | None = None,
        *,
        code: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.detail = detail or self.__class__.__doc__ or self.code
        if code:
            self.code = code
        self.headers = headers or {}
        super().__init__(self.detail)


class ValidationFailed(AppError, ValueError):
    """The request is well-formed but violates a business rule."""

    status_code = 400
    code = "VALIDATION_FAILED"


class NotAuthenticated(AppError):
    """Authentication is required."""

    status_code = 401
    code = "NOT_AUTHENTICATED"


class PermissionDenied(AppError):
    """The caller lacks permission for this resource."""

    status_code = 403
    code = "PERMISSION_DENIED"


class NotFound(AppError, LookupError):
    """The resource does not exist or is not visible to the caller."""

    status_code = 404
    code = "NOT_FOUND"


class Conflict(AppError, ValueError):
    """The resource changed concurrently or is in an incompatible state."""

    status_code = 409
    code = "CONFLICT"


class IdempotencyConflict(Conflict):
    """The idempotency key was reused with a different request."""

    code = "IDEMPOTENCY_KEY_REUSED"


class RateLimited(AppError):
    """Too many attempts. Please try again later."""

    status_code = 429
    code = "RATE_LIMITED"

    def __init__(self, detail: str | None = None, *, retry_after: int) -> None:
        super().__init__(detail, headers={"Retry-After": str(max(1, retry_after))})
        self.retry_after = retry_after


class DependencyUnavailable(AppError):
    """A required upstream dependency is unavailable."""

    status_code = 503
    code = "DEPENDENCY_UNAVAILABLE"


async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "code": exc.code},
        headers=exc.headers,
    )


UNIQUE_VIOLATION = "23505"


def is_unique_violation(exc: BaseException) -> bool:
    """True when a SQLAlchemy IntegrityError came from a unique constraint."""
    orig = getattr(exc, "orig", None)
    for candidate in (orig, getattr(orig, "__cause__", None)):
        code = getattr(candidate, "sqlstate", None) or getattr(candidate, "pgcode", None)
        if code == UNIQUE_VIOLATION:
            return True
    return False


async def integrity_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """A duplicate (school code, join request, ...) is the caller's conflict, not a 500.

    Most create paths check for duplicates first, but the check and the insert
    are not atomic, and some paths (school codes) never checked at all. Other
    integrity errors (foreign keys, NOT NULL) still indicate a server bug.
    """
    if is_unique_violation(exc):
        return JSONResponse(
            status_code=Conflict.status_code,
            content={
                "detail": "That record already exists. Refresh and try again.",
                "code": Conflict.code,
            },
        )
    logger.exception("Integrity error on %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred on the server."},
    )
