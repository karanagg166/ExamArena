"""Typed tool registry with per-role permission, read/draft classification and fencing.

Every tool handler performs the SAME authorization as the REST endpoint for that data
(it calls the existing permission helpers). The registry adds a second, independent
layer: agent allowlist + role allowlist + strict argument schema + timeout. There is no
``write``/``finalize`` kind: agents can only read or produce drafts for a human.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field, replace
from typing import Any, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, ValidationError

from app.ai.guardrails.injection import fence
from app.ai.runtime.context import AgentContext, ToolCallRecord

logger = logging.getLogger(__name__)
ToolKind = Literal["read", "draft"]
DENIED_MESSAGE = "Not authorized or not found."


class ToolArgs(BaseModel):
    """Base for tool argument models: unknown keys are rejected, strings are stripped."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_max_length=200)


class NoArgs(ToolArgs):
    pass


@dataclass
class ToolResult:
    data: dict[str, Any]
    facts: list[str] = field(default_factory=list)
    protected: list[str] = field(default_factory=list)  # strings the answer must not reveal
    drafts: list[dict[str, Any]] = field(default_factory=list)


Handler = Callable[[AgentContext, Any], Awaitable[ToolResult]]


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args_model: type[ToolArgs]
    handler: Handler
    roles: frozenset[str]
    kind: ToolKind = "read"
    timeout: float = 10.0

    def catalog_entry(self) -> dict[str, Any]:
        schema = self.args_model.model_json_schema()
        return {
            "name": self.name,
            "kind": self.kind,
            "description": self.description,
            "args": {k: v.get("type", "string") for k, v in schema.get("properties", {}).items()},
        }


class ToolRegistry:
    def __init__(self, tools: Iterable[Tool] = ()):
        self._tools: dict[str, Tool] = {}
        for tool in tools:
            self.register(tool)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Duplicate tool {tool.name}")
        if tool.kind not in ("read", "draft"):
            raise ValueError("Agents may only register read or draft tools")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    @property
    def names(self) -> list[str]:
        return sorted(self._tools)

    def with_overrides(self, handlers: dict[str, Handler]) -> ToolRegistry:
        """Copy with replaced handlers (offline evals); permissions/schemas unchanged."""
        return ToolRegistry(
            replace(tool, handler=handlers[tool.name]) if tool.name in handlers else tool
            for tool in self._tools.values()
        )

    def catalog(self, names: Iterable[str], role: str) -> list[dict[str, Any]]:
        return [
            self._tools[n].catalog_entry()
            for n in names
            if n in self._tools and role in self._tools[n].roles
        ]

    async def invoke(
        self,
        ctx: AgentContext,
        name: str,
        raw_args: dict[str, Any] | None,
        *,
        allowed: Iterable[str],
    ) -> tuple[ToolCallRecord, str]:
        """Run one tool call and return (trace record, fenced observation for the model)."""
        record, result = await self.run(ctx, name, raw_args, allowed=allowed)
        if result is None:
            message = {
                "denied": DENIED_MESSAGE,
                "INVALID_ARGS": "Invalid arguments.",
                "TIMEOUT": "Tool timed out.",
            }.get(record.status if record.status == "denied" else (record.reason or ""), "Tool failed.")
            return record, fence("tool_result", json.dumps({"error": message}))
        payload = ctx.pseudonymizer.scrub(json.dumps(result.data, default=str))
        return record, fence("tool_result", payload, limit=12000)

    async def run(
        self,
        ctx: AgentContext,
        name: str,
        raw_args: dict[str, Any] | None,
        *,
        allowed: Iterable[str],
    ) -> tuple[ToolCallRecord, ToolResult | None]:
        """Authorize, validate and execute; returns the record and the raw result (or None)."""
        tool = self._tools.get(name)
        if tool is None or name not in set(allowed):
            return self._record(ctx, name, "denied", "read", "TOOL_NOT_ALLOWED"), None
        if ctx.role not in tool.roles:
            return self._record(ctx, name, "denied", tool.kind, "ROLE_FORBIDDEN"), None
        try:
            args = tool.args_model.model_validate(raw_args or {})
        except ValidationError:
            return self._record(ctx, name, "error", tool.kind, "INVALID_ARGS"), None
        try:
            async with asyncio.timeout(tool.timeout):
                result = await tool.handler(ctx, args)
        except HTTPException as exc:
            status = "denied" if exc.status_code in (401, 403, 404) else "error"
            return self._record(ctx, name, status, tool.kind, f"HTTP_{exc.status_code}"), None
        except TimeoutError:
            return self._record(ctx, name, "error", tool.kind, "TIMEOUT"), None
        except Exception as exc:
            logger.exception("AI tool %s failed: %s", name, type(exc).__name__)
            return self._record(ctx, name, "error", tool.kind, "TOOL_ERROR"), None

        ctx.protected.update(p for p in result.protected if p)
        ctx.drafts.extend(result.drafts)
        facts = [ctx.pseudonymizer.scrub(f) for f in result.facts]
        record = self._record(ctx, name, "ok", tool.kind, None, " | ".join(facts)[:500])
        return record, result

    @staticmethod
    def _record(
        ctx: AgentContext, name: str, status: Any, kind: str, reason: str | None, summary: str = ""
    ) -> ToolCallRecord:
        record = ToolCallRecord(name, status, kind, reason, summary)
        ctx.tool_calls.append(record)
        return record
