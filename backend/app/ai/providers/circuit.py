"""Per-provider circuit breaker: open after N consecutive failures, half-open after cooldown."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from time import monotonic


@dataclass
class CircuitBreaker:
    failure_threshold: int = 3
    cooldown_seconds: float = 60.0
    clock: Callable[[], float] = monotonic
    _failures: dict[str, int] = field(default_factory=dict)
    _open_until: dict[str, float] = field(default_factory=dict)

    def allow(self, provider: str) -> bool:
        """Closed or half-open (cooldown elapsed) circuits admit a call."""
        until = self._open_until.get(provider)
        return until is None or self.clock() >= until

    def state(self, provider: str) -> str:
        until = self._open_until.get(provider)
        if until is None:
            return "closed"
        return "half_open" if self.clock() >= until else "open"

    def record_success(self, provider: str) -> None:
        self._failures.pop(provider, None)
        self._open_until.pop(provider, None)

    def record_failure(self, provider: str) -> None:
        if self.state(provider) == "half_open":
            # The probe failed: re-open immediately.
            self._open_until[provider] = self.clock() + self.cooldown_seconds
            return
        count = self._failures.get(provider, 0) + 1
        self._failures[provider] = count
        if count >= self.failure_threshold:
            self._open_until[provider] = self.clock() + self.cooldown_seconds
            self._failures[provider] = 0

    def snapshot(self) -> dict[str, str]:
        names = set(self._failures) | set(self._open_until)
        return {name: self.state(name) for name in sorted(names)}
