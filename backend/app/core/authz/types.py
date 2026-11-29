"""Value types shared by the ReBAC schema, engine, providers and backends."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ObjectRef:
    type: str
    id: str

    def __str__(self) -> str:
        return f"{self.type}:{self.id}"


@dataclass(frozen=True, slots=True)
class SubjectRef:
    """A subject: a concrete object, or a subject set ``type:id#relation``."""

    type: str
    id: str
    relation: str | None = None

    @property
    def object(self) -> ObjectRef:
        return ObjectRef(self.type, self.id)

    def __str__(self) -> str:
        suffix = f"#{self.relation}" if self.relation else ""
        return f"{self.type}:{self.id}{suffix}"


def user(user_id: str) -> SubjectRef:
    return SubjectRef("user", user_id)


class AuthzError(Exception):
    """Base error for authorization engine failures (always fail closed)."""


class SchemaError(AuthzError):
    """The schema DSL is malformed or references undefined names."""


class DepthExceeded(AuthzError):
    """Evaluation recursed deeper than the configured bound."""


class UnknownRelation(AuthzError):
    """A relation has no provider, or a permission name is undefined."""
