"""Optional SpiceDB backend (disabled by default; ``AUTHZ_BACKEND=spicedb``).

Requires the optional dependency: ``uv sync --extra spicedb`` (``authzed``).
The schema file is valid SpiceDB, so ``write_schema`` publishes it as-is.

Because the local engine derives relations from application tables, SpiceDB
needs those relations materialised as tuples. ``export_relationships`` streams
every tuple from the same provider views; a reconciliation job writes them
with TOUCH semantics. Until such a job runs continuously, SpiceDB decisions can
lag the database, which is why the in-process backend is the default.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterable
from typing import Any

from app.core.authz.engine import RelationProvider
from app.core.authz.types import ObjectRef, SubjectRef


def _sdk():
    try:
        from authzed.api import v1
    except ImportError as exc:  # pragma: no cover - exercised only when enabled
        raise RuntimeError(
            "AUTHZ_BACKEND=spicedb needs the optional 'authzed' package "
            "(uv sync --extra spicedb)"
        ) from exc
    return v1


class SpiceDBBackend:
    def __init__(self, endpoint: str, token: str, *, insecure: bool = False) -> None:
        v1 = _sdk()
        if insecure:
            self._client = v1.InsecureClient(endpoint, token)
        else:
            from grpcutil import bearer_token_credentials

            self._client = v1.AsyncClient(endpoint, bearer_token_credentials(token))
        self._v1 = v1

    def _obj(self, ref: ObjectRef):
        return self._v1.ObjectReference(object_type=ref.type, object_id=ref.id)

    def _subject(self, subject: SubjectRef):
        return self._v1.SubjectReference(
            object=self._obj(subject.object), optional_relation=subject.relation or ""
        )

    async def check(
        self, resource: ObjectRef, permission: str, subject: SubjectRef
    ) -> bool:
        v1 = self._v1
        response = await self._client.CheckPermission(
            v1.CheckPermissionRequest(
                resource=self._obj(resource),
                permission=permission,
                subject=self._subject(subject),
                consistency=v1.Consistency(fully_consistent=True),
            )
        )
        return (
            response.permissionship
            == v1.CheckPermissionResponse.PERMISSIONSHIP_HAS_PERMISSION
        )

    async def check_bulk(
        self, rtype: str, ids: Iterable[str], permission: str, subject: SubjectRef
    ) -> set[str]:
        return {
            rid
            for rid in set(ids)
            if await self.check(ObjectRef(rtype, rid), permission, subject)
        }

    async def lookup_resources(
        self, rtype: str, permission: str, subject: SubjectRef
    ) -> set[str]:
        stream = self._client.LookupResources(
            self._v1.LookupResourcesRequest(
                resource_object_type=rtype,
                permission=permission,
                subject=self._subject(subject),
            )
        )
        return {item.resource_object_id async for item in stream}

    async def lookup_subjects(
        self, resource: ObjectRef, permission: str, subject_type: str
    ) -> set[str]:
        stream = self._client.LookupSubjects(
            self._v1.LookupSubjectsRequest(
                resource=self._obj(resource),
                permission=permission,
                subject_object_type=subject_type,
            )
        )
        return {item.subject.subject_object_id async for item in stream}

    async def write_schema(self, schema_text: str) -> None:
        await self._client.WriteSchema(self._v1.WriteSchemaRequest(schema=schema_text))


async def export_relationships(
    session: Any, providers: dict[tuple[str, str], RelationProvider]
) -> AsyncIterator[tuple[ObjectRef, str, SubjectRef]]:
    """Yield every derived tuple (for SpiceDB bootstrap or drift audits)."""
    from sqlalchemy import select

    for (rtype, relation), provider in providers.items():
        build = getattr(provider, "build", None)
        if build is None:
            continue
        view = build().subquery()
        result = await session.stream(select(view.c.rid, view.c.sid))
        async for rid, sid in result:
            yield (
                ObjectRef(rtype, rid),
                relation,
                SubjectRef(provider.subject_type, sid),
            )
