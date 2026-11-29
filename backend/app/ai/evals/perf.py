"""Per-stage latency, tokens and cost collection for eval runs.

Stages: ``guards`` (input/content/output guards), ``routing`` (supervisor incl. its LLM
classifier), ``model`` (every other gateway call: agent steps, grading, drafting),
``tools`` (tool handlers) and ``retrieval`` (reserved for RAG-backed tools). Model time is
taken from the gateway observer so it is not double-counted inside routing.
"""

from __future__ import annotations

import time
from collections import defaultdict
from contextlib import contextmanager
from typing import Any

from app.ai.providers.gateway import LLMGateway
from app.ai.providers.pricing import CallRecord, percentiles, summarize_calls

STAGES = ("guards", "routing", "retrieval", "model", "tools")


class PerfCollector:
    def __init__(self) -> None:
        self.calls: list[CallRecord] = []
        self.cases: dict[str, dict[str, Any]] = {}
        self._case: str | None = None

    def attach(self, gateway: LLMGateway) -> LLMGateway:
        previous = gateway.observer

        def observe(record: CallRecord) -> None:
            self.calls.append(record)
            if self._case is not None:
                row = self.cases[self._case]
                row["calls"].append(record)
                stage = "routing" if record.purpose == "router" else "model"
                row["stages"][stage] += record.latency_ms
            if previous is not None:
                previous(record)

        gateway.observer = observe
        return gateway

    def note_wait(self, ms: float) -> None:
        """Live pacing sleeps are eval overhead, not product latency: exclude them."""
        if self._case is not None:
            self.cases[self._case]["paced_ms"] += ms

    def record(self, record: CallRecord) -> None:
        """Add a call made outside the gateway (scripted graders) to the current case."""
        self.calls.append(record)
        if self._case is not None:
            self.cases[self._case]["calls"].append(record)

    @contextmanager
    def case(self, suite: str, case_id: str):
        key = f"{suite}:{case_id}"
        self.cases[key] = {"suite": suite, "calls": [], "stages": defaultdict(float), "paced_ms": 0.0}
        self._case, started = key, time.perf_counter()
        try:
            yield
        finally:
            self.cases[key]["total_ms"] = (time.perf_counter() - started) * 1000 - self.cases[key]["paced_ms"]
            self._case = None

    @contextmanager
    def stage(self, name: str):
        """Time a non-model stage; model calls inside are subtracted (they are tallied separately)."""
        if self._case is None:
            yield
            return
        row = self.cases[self._case]
        before = sum(c.latency_ms for c in row["calls"]) + row["paced_ms"]
        started = time.perf_counter()
        try:
            yield
        finally:
            excluded = sum(c.latency_ms for c in row["calls"]) + row["paced_ms"] - before
            row["stages"][name] += max(0.0, (time.perf_counter() - started) * 1000 - excluded)

    def report(self) -> dict[str, Any]:
        rows = list(self.cases.values())
        suites: dict[str, dict[str, Any]] = {}
        for suite in sorted({row["suite"] for row in rows}):
            members = [row for row in rows if row["suite"] == suite]
            calls = [c for row in members for c in row["calls"]]
            suites[suite] = {
                "cases": len(members),
                "latency_ms": percentiles(row["total_ms"] for row in members),
                **summarize_calls(calls, requests=len(members)),
                "max_input_tokens_per_call": max((c.input_tokens for c in calls), default=0),
            }
        return {
            "stages": {stage: percentiles(row["stages"][stage] for row in rows if stage in row["stages"])
                       for stage in STAGES} | {"total": percentiles(row["total_ms"] for row in rows)},
            # Guard-only cases make no model call; per-request figures cover model-backed requests.
            "overall": summarize_calls(self.calls, requests=sum(row["suite"] != "guardrails" for row in rows)),
            "suites": suites,
            "provider_latency_ms": {
                purpose: percentiles(c.latency_ms for c in self.calls if c.purpose == purpose and c.ok)
                for purpose in sorted({c.purpose for c in self.calls})
            },
        }
