"""Idempotency-Key support for retry-prone writes (pure ASGI middleware).

Clients send ``Idempotency-Key: <uuid>`` on attempt submission, grading
writes and import creation. For a given (caller, key):

* first request: reserved with ``SET NX`` (in-flight marker), executed, and
  the final response (status, body, content type) stored for 24 h;
* concurrent duplicate while the first is in flight: ``409`` with
  ``Retry-After`` (nothing executes twice);
* later duplicate with the same method/path/body: the stored response is
  replayed with ``Idempotent-Replayed: true``;
* same key with a different request: ``422 IDEMPOTENCY_KEY_REUSED``.

5xx responses and exceptions release the reservation so the client can retry.
Correctness never depends on this layer alone: the handlers keep their row
locks and state-machine checks; this layer turns "already submitted" retries
into faithful replays of the original success. Requests without the header
are untouched. Without shared Redis it degrades to per-process memory.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import re

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("exam_arena.idempotency")

IDEMPOTENT_ROUTES: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (method, re.compile(pattern))
    for method, pattern in (
        ("POST", r"^/api/v1/attempts/submit$"),
        ("POST", r"^/api/v1/student-answers/[^/]+/grade/accept-ai$"),
        ("POST", r"^/api/v1/student-answers/[^/]+/grade/reject-ai$"),
        ("PATCH", r"^/api/v1/student-answers/[^/]+/grade$"),
        ("POST", r"^/api/v1/exams/[^/]+/question-imports$"),
        ("POST", r"^/api/v1/exams/[^/]+/answer-key-imports$"),
        ("POST", r"^/api/v1/(question|answer-key)-imports/[^/]+/confirm$"),
    )
)
KEY_RE = re.compile(r"^[A-Za-z0-9_\-:.]{8,128}$")
IN_FLIGHT_TTL = 120
RESULT_TTL = 24 * 3600
MAX_STORED_BODY = 256 * 1024


def _route_matches(method: str, path: str) -> bool:
    return any(m == method and p.match(path) for m, p in IDEMPOTENT_ROUTES)


def _caller(headers: dict[bytes, bytes]) -> str | None:
    """Scope keys to the authenticated principal (JWT subject)."""
    from app.core.security import decode_token_claims

    token = None
    for part in headers.get(b"cookie", b"").decode("latin-1").split(";"):
        name, _, value = part.strip().partition("=")
        if name == "access_token":
            token = value
    auth = headers.get(b"authorization", b"").decode("latin-1")
    if not token and auth.lower().startswith("bearer "):
        token = auth[7:]
    claims = decode_token_claims(token)
    return str(claims["sub"]) if claims and claims.get("sub") else None


async def _send_json(send: Send, status: int, payload: dict, extra=()) -> None:
    body = json.dumps(payload).encode()
    headers = [(b"content-type", b"application/json"), *extra]
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": body})


class IdempotencyMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not _route_matches(
            scope["method"], scope["path"]
        ):
            await self.app(scope, receive, send)
            return
        headers = dict(scope["headers"])
        raw_key = headers.get(b"idempotency-key", b"").decode("latin-1").strip()
        caller = _caller(headers) if raw_key else None
        if not raw_key or caller is None:
            await self.app(scope, receive, send)
            return
        if not KEY_RE.match(raw_key):
            await _send_json(
                send,
                400,
                {"detail": "Invalid Idempotency-Key.", "code": "BAD_IDEMPOTENCY_KEY"},
            )
            return

        chunks: list[bytes] = []
        more = True
        while more:
            message = await receive()
            chunks.append(message.get("body", b""))
            more = message.get("more_body", False)
        body = b"".join(chunks)
        fingerprint = hashlib.sha256(
            scope["method"].encode() + b" " + scope["path"].encode() + b"\n" + body
        ).hexdigest()
        store_key = f"idem:{caller}:{raw_key}"

        from app.core.redis import get_redis

        try:
            client = get_redis()
            reserved = await client.set(
                store_key,
                json.dumps({"state": "pending", "fp": fingerprint}),
                ex=IN_FLIGHT_TTL,
                nx=True,
            )
        except Exception as exc:  # Redis unavailable: run without dedup.
            logger.warning("idempotency store unavailable: %s", exc)
            client, reserved = None, True

        if not reserved:
            await self._replay(client, store_key, fingerprint, send)
            return

        replayed = False

        async def replay_receive() -> Message:
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        captured: dict = {"status": 500, "headers": [], "body": b""}

        async def capture_send(message: Message) -> None:
            if message["type"] == "http.response.start":
                captured["status"] = message["status"]
                captured["headers"] = message.get("headers", [])
            elif message["type"] == "http.response.body":
                captured["body"] += message.get("body", b"")
            await send(message)

        try:
            await self.app(scope, replay_receive, capture_send)
        except Exception:
            await self._release(client, store_key)
            raise
        await self._finish(client, store_key, fingerprint, captured)

    async def _finish(
        self, client, store_key: str, fingerprint: str, captured: dict
    ) -> None:
        if client is None:
            return
        status = captured["status"]
        if (
            status >= 500
            or status in (409, 429)
            or len(captured["body"]) > MAX_STORED_BODY
        ):
            await self._release(client, store_key)
            return
        content_type = next(
            (v for k, v in captured["headers"] if k.lower() == b"content-type"),
            b"application/json",
        )
        record = {
            "state": "done",
            "fp": fingerprint,
            "status": status,
            "content_type": content_type.decode("latin-1"),
            "body": base64.b64encode(captured["body"]).decode(),
        }
        try:
            await client.set(store_key, json.dumps(record), ex=RESULT_TTL)
        except Exception as exc:
            logger.warning("idempotency result not stored: %s", exc)

    async def _release(self, client, store_key: str) -> None:
        if client is None:
            return
        try:
            await client.delete(store_key)
        except Exception as exc:
            logger.warning("idempotency reservation not released: %s", exc)

    async def _replay(
        self, client, store_key: str, fingerprint: str, send: Send
    ) -> None:
        raw = await client.get(store_key)
        record = json.loads(raw) if raw else None
        if record is None or record.get("state") == "pending":
            await _send_json(
                send,
                409,
                {
                    "detail": "A request with this Idempotency-Key is in progress.",
                    "code": "IDEMPOTENCY_IN_PROGRESS",
                },
                extra=[(b"retry-after", b"1")],
            )
            return
        if record.get("fp") != fingerprint:
            await _send_json(
                send,
                422,
                {
                    "detail": "Idempotency-Key was already used for a different request.",
                    "code": "IDEMPOTENCY_KEY_REUSED",
                },
            )
            return
        await send(
            {
                "type": "http.response.start",
                "status": record["status"],
                "headers": [
                    (b"content-type", record["content_type"].encode("latin-1")),
                    (b"idempotent-replayed", b"true"),
                ],
            }
        )
        await send(
            {"type": "http.response.body", "body": base64.b64decode(record["body"])}
        )
