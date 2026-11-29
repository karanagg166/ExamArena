"""In-process, Zanzibar-style ReBAC for ExamArena.

Layers (see docs/architecture/AUTHZ.md):

* casbin (``app/core/rbac.py``) answers the coarse question "may this *role*
  perform this *action* at all?" with no database access;
* this package answers "may this *user* act on this *object*?" by evaluating
  the schema in ``examarena.zed`` against relations derived from existing
  tables (``providers.py``).

Public API: ``authorizer(session)`` returns a request-scoped backend with
``check``, ``check_bulk``, ``lookup_resources``, ``lookup_subjects`` and (local
backend) ``expand``; ``check(...)`` is a convenience that opens a session when
the caller has none. Every failure inside evaluation is a deny.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import event
from sqlalchemy.orm import Session

from app.core.authz.engine import Engine
from app.core.authz.providers import PLATFORM_ID, build_providers
from app.core.authz.schema import Schema, parse_schema
from app.core.authz.types import AuthzError, ObjectRef, SubjectRef, user

logger = logging.getLogger("exam_arena.authz")
SCHEMA_PATH = Path(__file__).with_name("examarena.zed")
_ENGINE_KEY = "authz_engine"


@lru_cache(maxsize=1)
def get_schema() -> Schema:
    return parse_schema(SCHEMA_PATH.read_text())


@lru_cache(maxsize=1)
def get_providers():
    return build_providers()


class LocalBackend:
    """Engine wrapper that turns any evaluation error into a deny."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    async def check(
        self, resource: ObjectRef, permission: str, subject: SubjectRef
    ) -> bool:
        return resource.id in await self.check_bulk(
            resource.type, [resource.id], permission, subject
        )

    async def check_bulk(
        self, rtype: str, ids: Iterable[str], permission: str, subject: SubjectRef
    ) -> set[str]:
        try:
            return await self.engine.check_bulk(rtype, ids, permission, subject)
        except AuthzError as exc:
            logger.error("authz check failed closed: %s", exc)
            return set()

    async def lookup_resources(
        self, rtype: str, permission: str, subject: SubjectRef
    ) -> set[str]:
        try:
            return await self.engine.lookup_resources(rtype, permission, subject)
        except AuthzError as exc:
            logger.error("authz lookup failed closed: %s", exc)
            return set()

    async def lookup_subjects(
        self, resource: ObjectRef, permission: str, subject_type: str
    ) -> set[str]:
        try:
            return await self.engine.lookup_subjects(
                resource.type, resource.id, permission, subject_type
            )
        except AuthzError as exc:
            logger.error("authz lookup_subjects failed closed: %s", exc)
            return set()

    async def expand(self, resource: ObjectRef, permission: str) -> dict[str, Any]:
        return await self.engine.expand(resource.type, resource.id, permission)


def _new_backend(session: Any):
    from app.core.config import settings

    if settings.AUTHZ_BACKEND.lower() == "spicedb":
        from app.core.authz.spicedb import SpiceDBBackend

        return SpiceDBBackend(
            settings.SPICEDB_ENDPOINT or "",
            settings.SPICEDB_TOKEN or "",
            insecure=settings.SPICEDB_INSECURE,
        )
    return LocalBackend(Engine(get_schema(), get_providers(), session))


def authorizer(session: Any):
    """Return the backend memoized on this session until its next flush/commit."""
    info = session.info
    backend = info.get(_ENGINE_KEY)
    if backend is None:
        backend = info[_ENGINE_KEY] = _new_backend(session)
    return backend


def invalidate(session: Any) -> None:
    """Forget memoized decisions, e.g. before re-checking grants after slow
    upstream work during which another transaction may have revoked them."""
    session.info.pop(_ENGINE_KEY, None)


def _drop_memo(sync_session: Session, *_args) -> None:
    sync_session.info.pop(_ENGINE_KEY, None)


# Writes invalidate the request-scoped memo: decisions never outlive the data
# they were computed from, even inside one long-lived session.
for _event in ("after_flush", "after_commit", "after_rollback", "after_soft_rollback"):
    event.listen(Session, _event, _drop_memo)


async def check(
    resource_type: str,
    resource_id: str,
    permission: str,
    user_id: str,
    session: Any = None,
) -> bool:
    if session is not None:
        return await authorizer(session).check(
            ObjectRef(resource_type, resource_id), permission, user(user_id)
        )
    import app.core.database as database

    async with database.get_session() as own:
        return await authorizer(own).check(
            ObjectRef(resource_type, resource_id), permission, user(user_id)
        )


__all__ = [
    "PLATFORM_ID",
    "LocalBackend",
    "ObjectRef",
    "SubjectRef",
    "authorizer",
    "check",
    "get_providers",
    "get_schema",
    "invalidate",
    "user",
]
