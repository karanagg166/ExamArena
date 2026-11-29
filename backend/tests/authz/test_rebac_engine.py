"""Schema DSL, evaluation semantics and deny-by-default (no database)."""

from __future__ import annotations

import pytest

from app.core.authz import LocalBackend, get_providers, get_schema
from app.core.authz.engine import Engine
from app.core.authz.schema import parse_schema
from app.core.authz.types import (
    DepthExceeded,
    ObjectRef,
    SchemaError,
    SubjectRef,
    UnknownRelation,
)


class TupleProvider:
    """In-memory provider: a list of (resource_id, SubjectRef) tuples."""

    def __init__(self, tuples):
        self.tuples = list(tuples)
        self.calls = 0

    async def by_resources(self, session, ids):
        self.calls += 1
        return [(r, s) for r, s in self.tuples if r in set(ids)]

    async def by_subjects(self, session, subjects):
        self.calls += 1
        return [(r, s) for r, s in self.tuples if s in set(subjects)]


SCHEMA = """
definition user {}
definition team {
    relation member: user
    relation banned: user
}
definition doc {
    relation owner: user
    relation team: team
    relation reader: user | team#member
    relation archived_by: user
    permission edit = owner
    permission read = (edit + reader + team->member) - team->banned
    permission both = owner & reader
    permission loop = loop + owner
    permission empty = nil
}
"""

U = {name: SubjectRef("user", name) for name in ("ann", "bob", "cat", "dan")}


def make_engine(overrides=None):
    tuples = {
        ("team", "member"): [("t1", U["bob"]), ("t1", U["cat"]), ("t2", U["dan"])],
        ("team", "banned"): [("t1", U["cat"])],
        ("doc", "owner"): [("d1", U["ann"]), ("d2", U["bob"])],
        ("doc", "team"): [("d1", SubjectRef("team", "t1"))],
        ("doc", "reader"): [
            ("d2", U["ann"]),
            ("d3", SubjectRef("team", "t2", "member")),
        ],
        ("doc", "archived_by"): [],
    }
    tuples.update(overrides or {})
    providers = {key: TupleProvider(v) for key, v in tuples.items()}
    return Engine(parse_schema(SCHEMA), providers, session=None, max_depth=8), providers


# ── parser / validator ─────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("definition a { relation r: ghost }", "unknown type"),
        (
            "definition u {} definition a { relation r: u permission p = q }",
            "unknown name",
        ),
        (
            "definition u {} definition a { relation r: u permission p = r permission x = p->r }",
            "must be a relation",
        ),
        (
            "definition u {} definition a { relation r: u permission p = r->nope }",
            "has no",
        ),
        ("definition u {} definition u {}", "duplicate definition"),
        ("definition u { relation r: u relation r: u }", "duplicate member"),
        ("definition u { relation r: u$ }", "unexpected character"),
        ("definition u { relation r: u", "unexpected end"),
    ],
)
def test_schema_errors(text, message):
    with pytest.raises(SchemaError, match=message):
        parse_schema(text)


def test_operator_precedence_matches_spicedb():
    expr = (
        parse_schema(
            "definition u {} definition a { relation x: u relation y: u relation z: u "
            "permission p = x + y & z - x }"
        )
        .definitions["a"]
        .permissions["p"]
    )
    # union is loosest: x + ((y & (z - x)))
    assert expr.op == "union"
    assert expr.right.op == "intersection"
    assert expr.right.right.op == "exclusion"


def test_examarena_schema_parses_and_every_relation_has_a_provider():
    schema = get_schema()
    providers = get_providers()
    declared = {
        (d.name, rel) for d in schema.definitions.values() for rel in d.relations
    }
    assert declared == set(providers), declared ^ set(providers)


# ── semantics ──────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_union_arrow_subject_set_and_exclusion():
    engine, _ = make_engine()
    read = {
        name: await engine.check_bulk("doc", ["d1", "d2", "d3"], "read", U[name])
        for name in U
    }
    assert read["ann"] == {"d1", "d2"}  # owner of d1, direct reader of d2
    assert read["bob"] == {"d1", "d2"}  # team t1 member via arrow; owner of d2
    assert read["cat"] == set()  # t1 member but banned on t1
    assert read["dan"] == {"d3"}  # reader via subject set team:t2#member


@pytest.mark.asyncio
async def test_intersection_and_nil():
    engine, _ = make_engine()
    assert await engine.check_bulk("doc", ["d1", "d2"], "both", U["ann"]) == set()
    engine, _ = make_engine({("doc", "reader"): [("d1", U["ann"])]})
    assert await engine.check("doc", "d1", "both", U["ann"])
    assert not await engine.check("doc", "d1", "empty", U["ann"])


@pytest.mark.asyncio
async def test_lookup_resources_and_subjects():
    engine, _ = make_engine()
    assert await engine.lookup_resources("doc", "read", U["bob"]) == {"d1", "d2"}
    assert await engine.lookup_resources("doc", "read", U["dan"]) == {"d3"}
    assert await engine.lookup_resources("doc", "read", U["cat"]) == set()
    assert await engine.lookup_subjects("doc", "d1", "read", "user") == {"ann", "bob"}
    assert await engine.lookup_subjects("doc", "d3", "read", "user") == {"dan"}


@pytest.mark.asyncio
async def test_expand_tree_shows_arrows():
    engine, _ = make_engine()
    tree = await engine.expand("doc", "d1", "read")
    assert tree["node"] == "doc:d1#read"
    assert "team:t1#member" in repr(tree)
    assert "'op': 'exclusion'" in repr(tree)


@pytest.mark.asyncio
async def test_request_scoped_memoization():
    engine, providers = make_engine()
    await engine.check("doc", "d1", "read", U["bob"])
    calls = sum(p.calls for p in providers.values())
    await engine.check("doc", "d1", "read", U["bob"])
    assert sum(p.calls for p in providers.values()) == calls
    # A different subject reuses fetched tuples (pair memo), not decisions.
    await engine.check("doc", "d1", "read", U["ann"])
    assert engine.stats["pair_memo_hits"] > 0


@pytest.mark.asyncio
async def test_bulk_check_issues_one_query_per_relation():
    engine, providers = make_engine()
    await engine.check_bulk("doc", ["d1", "d2", "d3", "d4"], "edit", U["ann"])
    assert providers[("doc", "owner")].calls == 1


# ── deny by default ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cycles_hit_the_depth_bound_and_fail_closed():
    engine, _ = make_engine({("doc", "owner"): []})
    with pytest.raises(DepthExceeded):
        await engine.check("doc", "d1", "loop", U["ann"])
    backend = LocalBackend(make_engine({("doc", "owner"): []})[0])
    assert not await backend.check(ObjectRef("doc", "d1"), "loop", U["ann"])


@pytest.mark.asyncio
async def test_unknown_names_and_missing_providers_deny():
    engine, providers = make_engine()
    with pytest.raises(UnknownRelation):
        await engine.check("doc", "d1", "delete", U["ann"])
    backend = LocalBackend(engine)
    assert not await backend.check(ObjectRef("doc", "d1"), "delete", U["ann"])
    del providers[("doc", "owner")]
    engine2 = Engine(parse_schema(SCHEMA), providers, session=None)
    assert not await LocalBackend(engine2).check(
        ObjectRef("doc", "d1"), "edit", U["ann"]
    )
    assert (
        await LocalBackend(engine2).lookup_resources("doc", "edit", U["ann"]) == set()
    )


@pytest.mark.asyncio
async def test_unknown_resources_and_subjects_deny():
    engine, _ = make_engine()
    assert not await engine.check("doc", "missing", "read", U["ann"])
    assert not await engine.check("doc", "d1", "read", SubjectRef("user", "ghost"))
