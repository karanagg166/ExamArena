"""A SpiceDB-compatible subset of the schema language.

Supported::

    // comments and /* block comments */
    definition school {
        relation owner: user
        relation platform: platform
        relation viewer: user | class#member      // subject sets
        permission manage = owner + platform->admin
        permission view = (manage + viewer) - banned & active
    }

Operators, loosest to tightest binding: ``+`` union, ``&`` intersection,
``-`` exclusion, ``->`` arrow; all left-associative, parentheses group. As in
SpiceDB, the left side of an arrow must be a *relation* (a tupleset), and
``nil`` is the empty set. The schema text is valid SpiceDB, so the same file
can be written to a SpiceDB cluster by the optional adapter.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.core.authz.types import SchemaError

# ── AST ────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Ref:
    name: str


@dataclass(frozen=True)
class Arrow:
    tupleset: str
    target: str


@dataclass(frozen=True)
class Nil:
    pass


@dataclass(frozen=True)
class SetOp:
    op: str  # "union" | "intersection" | "exclusion"
    left: Expr
    right: Expr


Expr = Ref | Arrow | Nil | SetOp


@dataclass(frozen=True)
class AllowedSubject:
    type: str
    relation: str | None = None


@dataclass
class Definition:
    name: str
    relations: dict[str, tuple[AllowedSubject, ...]] = field(default_factory=dict)
    permissions: dict[str, Expr] = field(default_factory=dict)

    def has(self, name: str) -> bool:
        return name in self.relations or name in self.permissions


@dataclass
class Schema:
    definitions: dict[str, Definition]
    source: str = ""

    def definition(self, name: str) -> Definition:
        try:
            return self.definitions[name]
        except KeyError as exc:
            raise SchemaError(f"unknown definition '{name}'") from exc


# ── lexer ──────────────────────────────────────────────────────────────────

_TOKEN = re.compile(
    r"\s+|//[^\n]*|/\*.*?\*/"
    r"|(?P<arrow>->)|(?P<sym>[{}():|=+&\-#*])|(?P<ident>[A-Za-z_][A-Za-z0-9_/]*)",
    re.S,
)


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    pos = 0
    while pos < len(text):
        match = _TOKEN.match(text, pos)
        if not match:
            line = text.count("\n", 0, pos) + 1
            raise SchemaError(f"unexpected character {text[pos]!r} on line {line}")
        pos = match.end()
        kind = match.lastgroup
        if kind:
            tokens.append(match.group(kind))
    return tokens


# ── parser ─────────────────────────────────────────────────────────────────


class _Parser:
    def __init__(self, tokens: list[str]) -> None:
        self.tokens = tokens
        self.i = 0

    def peek(self) -> str | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def take(self, expected: str | None = None) -> str:
        token = self.peek()
        if token is None:
            raise SchemaError(
                f"unexpected end of schema, expected {expected or 'token'}"
            )
        if expected is not None and token != expected:
            raise SchemaError(f"expected '{expected}', got '{token}'")
        self.i += 1
        return token

    def ident(self) -> str:
        token = self.take()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_/]*", token):
            raise SchemaError(f"expected identifier, got '{token}'")
        return token

    def schema(self) -> dict[str, Definition]:
        definitions: dict[str, Definition] = {}
        while self.peek() is not None:
            self.take("definition")
            name = self.ident()
            if name in definitions:
                raise SchemaError(f"duplicate definition '{name}'")
            definitions[name] = self.body(name)
        return definitions

    def body(self, name: str) -> Definition:
        definition = Definition(name)
        self.take("{")
        while self.peek() != "}":
            keyword = self.take()
            member = self.ident()
            if definition.has(member):
                raise SchemaError(f"duplicate member '{name}#{member}'")
            if keyword == "relation":
                self.take(":")
                definition.relations[member] = self.subjects()
            elif keyword == "permission":
                self.take("=")
                definition.permissions[member] = self.union()
            else:
                raise SchemaError(f"expected relation or permission, got '{keyword}'")
        self.take("}")
        return definition

    def subjects(self) -> tuple[AllowedSubject, ...]:
        allowed = [self.subject()]
        while self.peek() == "|":
            self.take("|")
            allowed.append(self.subject())
        return tuple(allowed)

    def subject(self) -> AllowedSubject:
        type_name = self.ident()
        if self.peek() == "#":
            self.take("#")
            return AllowedSubject(type_name, self.ident())
        return AllowedSubject(type_name)

    def union(self) -> Expr:
        expr = self.intersection()
        while self.peek() == "+":
            self.take("+")
            expr = SetOp("union", expr, self.intersection())
        return expr

    def intersection(self) -> Expr:
        expr = self.exclusion()
        while self.peek() == "&":
            self.take("&")
            expr = SetOp("intersection", expr, self.exclusion())
        return expr

    def exclusion(self) -> Expr:
        expr = self.atom()
        while self.peek() == "-":
            self.take("-")
            expr = SetOp("exclusion", expr, self.atom())
        return expr

    def atom(self) -> Expr:
        if self.peek() == "(":
            self.take("(")
            expr = self.union()
            self.take(")")
            return expr
        name = self.ident()
        if name == "nil":
            return Nil()
        if self.peek() == "->":
            self.take("->")
            return Arrow(name, self.ident())
        return Ref(name)


# ── validation ─────────────────────────────────────────────────────────────


def _refs(expr: Expr):
    if isinstance(expr, SetOp):
        yield from _refs(expr.left)
        yield from _refs(expr.right)
    elif not isinstance(expr, Nil):
        yield expr


def _validate(definitions: dict[str, Definition]) -> None:
    for definition in definitions.values():
        for relation, allowed in definition.relations.items():
            for subject in allowed:
                target = definitions.get(subject.type)
                if target is None:
                    raise SchemaError(
                        f"{definition.name}#{relation}: unknown type '{subject.type}'"
                    )
                if subject.relation and not target.has(subject.relation):
                    raise SchemaError(
                        f"{definition.name}#{relation}: unknown subject set "
                        f"'{subject.type}#{subject.relation}'"
                    )
        for permission, expr in definition.permissions.items():
            where = f"{definition.name}#{permission}"
            for ref in _refs(expr):
                if isinstance(ref, Ref):
                    if not definition.has(ref.name):
                        raise SchemaError(f"{where}: unknown name '{ref.name}'")
                    continue
                allowed = definition.relations.get(ref.tupleset)
                if allowed is None:
                    raise SchemaError(
                        f"{where}: arrow left side '{ref.tupleset}' must be a relation"
                    )
                for subject in allowed:
                    if not definitions[subject.type].has(ref.target):
                        raise SchemaError(
                            f"{where}: '{subject.type}' has no '{ref.target}'"
                        )


def parse_schema(text: str) -> Schema:
    definitions = _Parser(_tokenize(text)).schema()
    _validate(definitions)
    return Schema(definitions, source=text)
