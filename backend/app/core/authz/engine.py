"""Zanzibar-style evaluator: check, lookup_resources, lookup_subjects, expand.

Relations are never stored as tuples here. Each ``(type, relation)`` is backed
by a ``RelationProvider`` that reads the application's own tables, so
authorization always reflects the current source of truth.

* Request scoped: one ``Engine`` per request/session; results and provider
  reads are memoized for its lifetime only (no cross-request staleness).
* Batched: checks evaluate a *set* of resource ids at once, so a permission
  over N resources costs one query per relation in its expression, not N.
* Bounded: recursion deeper than ``max_depth`` raises ``DepthExceeded``;
  public callers translate that into a deny (fail closed).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Protocol

from app.core.authz.schema import Arrow, Expr, Nil, Ref, Schema, SetOp
from app.core.authz.types import DepthExceeded, SubjectRef, UnknownRelation

Pairs = list[tuple[str, SubjectRef]]


class RelationProvider(Protocol):
    async def by_resources(self, session: Any, ids: Sequence[str]) -> Pairs: ...

    async def by_subjects(
        self, session: Any, subjects: Sequence[SubjectRef]
    ) -> Pairs: ...


class Engine:
    def __init__(
        self,
        schema: Schema,
        providers: Mapping[tuple[str, str], RelationProvider],
        session: Any,
        *,
        max_depth: int = 16,
    ) -> None:
        self.schema = schema
        self.providers = providers
        self.session = session
        self.max_depth = max_depth
        self.stats: Counter[str] = Counter()
        self._pairs: dict[tuple[str, str], dict[str, tuple[SubjectRef, ...]]] = {}
        self._checks: dict[tuple[str, str, SubjectRef], dict[str, bool]] = {}
        self._lookups: dict[tuple[str, str, SubjectRef], frozenset[str]] = {}

    # ── provider access ────────────────────────────────────────────────────

    def _provider(self, rtype: str, relation: str) -> RelationProvider:
        provider = self.providers.get((rtype, relation))
        if provider is None:
            raise UnknownRelation(f"no provider for {rtype}#{relation}")
        return provider

    async def _subjects_of(
        self, rtype: str, relation: str, ids: Iterable[str]
    ) -> dict[str, tuple[SubjectRef, ...]]:
        memo = self._pairs.setdefault((rtype, relation), {})
        ids = list(dict.fromkeys(ids))
        missing = [i for i in ids if i not in memo]
        self.stats["pair_memo_hits"] += len(ids) - len(missing)
        if missing:
            self.stats["provider_queries"] += 1
            rows = await self._provider(rtype, relation).by_resources(
                self.session, missing
            )
            grouped: dict[str, list[SubjectRef]] = defaultdict(list)
            for rid, subject in rows:
                grouped[rid].append(subject)
            for rid in missing:
                memo[rid] = tuple(grouped.get(rid, ()))
        return {i: memo[i] for i in ids}

    async def _resources_of(
        self, rtype: str, relation: str, subjects: Sequence[SubjectRef]
    ) -> set[str]:
        if not subjects:
            return set()
        self.stats["provider_queries"] += 1
        rows = await self._provider(rtype, relation).by_subjects(self.session, subjects)
        return {rid for rid, _ in rows}

    def _guard(self, depth: int) -> None:
        if depth > self.max_depth:
            raise DepthExceeded(f"authorization depth exceeded {self.max_depth}")

    def _is_permission(self, rtype: str, name: str) -> bool:
        definition = self.schema.definition(rtype)
        if name in definition.permissions:
            return True
        if name in definition.relations:
            return False
        raise UnknownRelation(f"{rtype} has no relation or permission '{name}'")

    # ── check ──────────────────────────────────────────────────────────────

    async def check(
        self, rtype: str, rid: str, permission: str, subject: SubjectRef
    ) -> bool:
        return rid in await self.check_bulk(rtype, [rid], permission, subject)

    async def check_bulk(
        self,
        rtype: str,
        ids: Iterable[str],
        permission: str,
        subject: SubjectRef,
        depth: int = 0,
    ) -> set[str]:
        """Return the subset of ``ids`` on which ``subject`` has ``permission``."""
        self._guard(depth)
        wanted = set(ids)
        memo = self._checks.setdefault((rtype, permission, subject), {})
        unknown = wanted - memo.keys()
        self.stats["check_memo_hits"] += len(wanted) - len(unknown)
        if unknown:
            if self._is_permission(rtype, permission):
                expr = self.schema.definition(rtype).permissions[permission]
                granted = await self._eval(rtype, expr, unknown, subject, depth + 1)
            else:
                granted = await self._direct(rtype, permission, unknown, subject, depth)
            for rid in unknown:
                memo[rid] = rid in granted
        return {rid for rid in wanted if memo[rid]}

    async def _direct(
        self, rtype: str, relation: str, ids: set[str], subject: SubjectRef, depth: int
    ) -> set[str]:
        related = await self._subjects_of(rtype, relation, ids)
        granted = {rid for rid, subs in related.items() if subject in subs}
        # Subject sets (type:id#rel) grant when the subject holds that rel.
        nested: dict[tuple[str, str], dict[str, set[str]]] = defaultdict(
            lambda: defaultdict(set)
        )
        for rid, subs in related.items():
            if rid in granted:
                continue
            for s in subs:
                if s.relation:
                    nested[(s.type, s.relation)][s.id].add(rid)
        for (stype, srel), owners in nested.items():
            hits = await self.check_bulk(stype, owners, srel, subject, depth + 1)
            for sid in hits:
                granted |= owners[sid]
        return granted

    async def _eval(
        self, rtype: str, expr: Expr, ids: set[str], subject: SubjectRef, depth: int
    ) -> set[str]:
        if not ids or isinstance(expr, Nil):
            return set()
        if isinstance(expr, Ref):
            return await self.check_bulk(rtype, ids, expr.name, subject, depth)
        if isinstance(expr, Arrow):
            related = await self._subjects_of(rtype, expr.tupleset, ids)
            by_type: dict[str, dict[str, set[str]]] = defaultdict(
                lambda: defaultdict(set)
            )
            for rid, subs in related.items():
                for s in subs:
                    by_type[s.type][s.id].add(rid)
            granted: set[str] = set()
            for stype, owners in by_type.items():
                hits = await self.check_bulk(
                    stype, owners, expr.target, subject, depth + 1
                )
                for sid in hits:
                    granted |= owners[sid]
            return granted
        left = await self._eval(rtype, expr.left, ids, subject, depth)
        if expr.op == "union":
            return left | await self._eval(
                rtype, expr.right, ids - left, subject, depth
            )
        right = await self._eval(rtype, expr.right, left, subject, depth)
        return left & right if expr.op == "intersection" else left - right

    # ── lookup_resources ───────────────────────────────────────────────────

    async def lookup_resources(
        self, rtype: str, permission: str, subject: SubjectRef, depth: int = 0
    ) -> set[str]:
        """All ``rtype`` ids on which ``subject`` has ``permission``."""
        self._guard(depth)
        key = (rtype, permission, subject)
        if key not in self._lookups:
            definition = self.schema.definition(rtype)
            if self._is_permission(rtype, permission):
                found = await self._reverse(
                    rtype, definition.permissions[permission], subject, depth + 1
                )
            else:
                found = await self._reverse_direct(rtype, permission, subject, depth)
            self._lookups[key] = frozenset(found)
        return set(self._lookups[key])

    async def _reverse_direct(
        self, rtype: str, relation: str, subject: SubjectRef, depth: int
    ) -> set[str]:
        found = await self._resources_of(rtype, relation, [subject])
        for allowed in self.schema.definition(rtype).relations[relation]:
            if allowed.relation:
                holders = await self.lookup_resources(
                    allowed.type, allowed.relation, subject, depth + 1
                )
                sets = [SubjectRef(allowed.type, h, allowed.relation) for h in holders]
                found |= await self._resources_of(rtype, relation, sets)
        return found

    async def _reverse(
        self, rtype: str, expr: Expr, subject: SubjectRef, depth: int
    ) -> set[str]:
        if isinstance(expr, Nil):
            return set()
        if isinstance(expr, Ref):
            return await self.lookup_resources(rtype, expr.name, subject, depth)
        if isinstance(expr, Arrow):
            found: set[str] = set()
            allowed = self.schema.definition(rtype).relations[expr.tupleset]
            for stype in dict.fromkeys(a.type for a in allowed if not a.relation):
                objs = await self.lookup_resources(
                    stype, expr.target, subject, depth + 1
                )
                refs = [SubjectRef(stype, o) for o in sorted(objs)]
                found |= await self._resources_of(rtype, expr.tupleset, refs)
            return found
        left = await self._reverse(rtype, expr.left, subject, depth)
        if expr.op == "union":
            return left | await self._reverse(rtype, expr.right, subject, depth)
        right = await self._eval(rtype, expr.right, left, subject, depth)
        return left & right if expr.op == "intersection" else left - right

    # ── lookup_subjects / expand ───────────────────────────────────────────

    async def lookup_subjects(
        self, rtype: str, rid: str, permission: str, subject_type: str, depth: int = 0
    ) -> set[str]:
        """All ``subject_type`` ids holding ``permission`` on ``rtype:rid``."""
        self._guard(depth)
        definition = self.schema.definition(rtype)
        if self._is_permission(rtype, permission):
            return await self._forward(
                rtype, rid, definition.permissions[permission], subject_type, depth + 1
            )
        found: set[str] = set()
        for s in (await self._subjects_of(rtype, permission, [rid]))[rid]:
            if s.relation:
                found |= await self.lookup_subjects(
                    s.type, s.id, s.relation, subject_type, depth + 1
                )
            elif s.type == subject_type:
                found.add(s.id)
        return found

    async def _forward(
        self, rtype: str, rid: str, expr: Expr, subject_type: str, depth: int
    ) -> set[str]:
        if isinstance(expr, Nil):
            return set()
        if isinstance(expr, Ref):
            return await self.lookup_subjects(
                rtype, rid, expr.name, subject_type, depth
            )
        if isinstance(expr, Arrow):
            found: set[str] = set()
            for s in (await self._subjects_of(rtype, expr.tupleset, [rid]))[rid]:
                found |= await self.lookup_subjects(
                    s.type, s.id, expr.target, subject_type, depth + 1
                )
            return found
        left = await self._forward(rtype, rid, expr.left, subject_type, depth)
        right = await self._forward(rtype, rid, expr.right, subject_type, depth)
        if expr.op == "union":
            return left | right
        return left & right if expr.op == "intersection" else left - right

    async def expand(
        self, rtype: str, rid: str, permission: str, depth: int = 0
    ) -> dict[str, Any]:
        """Return the userset tree for ``rtype:rid#permission`` (debugging)."""
        self._guard(depth)
        node = f"{rtype}:{rid}#{permission}"
        definition = self.schema.definition(rtype)
        if not self._is_permission(rtype, permission):
            subjects = (await self._subjects_of(rtype, permission, [rid]))[rid]
            return {"node": node, "subjects": sorted(str(s) for s in subjects)}
        tree = await self._expand_expr(
            rtype, rid, definition.permissions[permission], depth + 1
        )
        return {"node": node, "children": [tree]}

    async def _expand_expr(
        self, rtype: str, rid: str, expr: Expr, depth: int
    ) -> dict[str, Any]:
        if isinstance(expr, Nil):
            return {"op": "nil"}
        if isinstance(expr, Ref):
            return await self.expand(rtype, rid, expr.name, depth)
        if isinstance(expr, Arrow):
            related = (await self._subjects_of(rtype, expr.tupleset, [rid]))[rid]
            return {
                "op": "arrow",
                "via": f"{rtype}:{rid}#{expr.tupleset}",
                "children": [
                    await self.expand(s.type, s.id, expr.target, depth + 1)
                    for s in related
                ],
            }
        return {
            "op": expr.op,
            "children": [
                await self._expand_expr(rtype, rid, expr.left, depth),
                await self._expand_expr(rtype, rid, expr.right, depth),
            ],
        }
