# ExamArena backend: low-level design

Module map for the production-hardening concerns. Each section names the
code, the invariant it protects, and the test that proves it.

## 1. Credential and access-code rate limiting

`app/core/rate_limit.py` — `RateLimiter(name, limit, window_seconds)`.

```mermaid
flowchart TD
    A[retry_after key] --> B{shared Redis?}
    B -- no / InMemory --> L[per-process SlidingWindowLimiter]
    B -- yes --> S[EVAL Lua:<br/>ZREMRANGEBYSCORE, ZCARD,<br/>oldest score -> wait]
    S -- error --> L
    H[hit key] --> L2[record locally too]
    H --> S2[EVAL Lua: + ZADD now, PEXPIRE window]
```

* One Lua script works on TCP Redis (`eval`) and Upstash REST (`["EVAL", ...]`),
  so check-and-record is atomic across workers and instances.
* Keys: `ratelimit:login-client:{ip}|{email}`, `ratelimit:login-account:{email}`,
  `ratelimit:signup-client:{ip}`, `ratelimit:exam-access:{studentId}:{examId}`.
* Fallback: Redis absent or failing → per-process window (hits are always
  recorded locally so the fallback starts from real counts). Never fails open
  completely, never turns a Redis outage into a login outage.
* Exam access password: checked *before* the bcrypt comparison (which now runs
  off the event loop); exceeding `EXAM_ACCESS_MAX_FAILURES` (5 / 15 min) returns
  `429 RATE_LIMITED` with `Retry-After`, even for the right password.
* Tests: `tests/unit/test_distributed_rate_limit.py` (two limiter instances
  sharing one real Redis window, broken Redis fallback, spoofed XFF cannot
  rotate past the login lock, access-password lockout end to end).

## 2. Client IP behind proxies

`app/core/client_ip.py::resolve_client_ip(peer, xff, trusted_hops, trusted_cidrs)`.

| Mode | Rule |
|---|---|
| `TRUSTED_PROXY_HOPS` unset | 1 on Vercel (its edge overwrites `X-Forwarded-For` with the client IP), otherwise 0 |
| hops = 0, no CIDRs | TCP peer; header ignored |
| hops = N | N-th entry from the right (each trusted proxy appends one); fewer entries than N → peer |
| CIDRs | header honoured only if the peer is trusted; walk right-to-left skipping trusted addresses |

Entries must parse as IPs (ports tolerated); anything else falls back to the
peer. Render: `TRUSTED_PROXY_HOPS=1` in `render.yaml`. Uvicorn's own
`--proxy-headers` only trusts `127.0.0.1` by default, so it does not rewrite
the peer first.

## 3. Idempotency keys

`app/core/idempotency.py` — pure ASGI middleware (no body-consumption issues),
applied to: `POST /attempts/submit`, `POST|PATCH /student-answers/{id}/grade*`,
`POST /exams/{id}/question-imports`, `POST /exams/{id}/answer-key-imports`,
`POST /(question|answer-key)-imports/{id}/confirm`.

```mermaid
sequenceDiagram
    participant C as Client
    participant M as Middleware
    participant R as Redis
    participant H as Handler
    C->>M: POST + Idempotency-Key k
    M->>R: SET idem:{user}:{k} {pending, fp} NX EX 120
    alt reserved
        M->>H: execute (body replayed)
        H-->>M: response
        alt 2xx/4xx (not 409/429)
            M->>R: SET {done, fp, status, body} EX 24h
        else 5xx / exception
            M->>R: DEL (client may retry)
        end
        M-->>C: response
    else exists
        M->>R: GET
        alt pending
            M-->>C: 409 IDEMPOTENCY_IN_PROGRESS, Retry-After
        else fingerprint differs
            M-->>C: 422 IDEMPOTENCY_KEY_REUSED
        else done
            M-->>C: stored response + Idempotent-Replayed: true
        end
    end
```

* Keys are scoped to the JWT subject; fingerprint = SHA-256(method, path, body).
* The handlers keep their own guarantees (row locks, state machine), so this
  layer only converts "already submitted" retries into faithful replays.
* Import jobs are enqueued with `_job_id = "{kind}-import:{id}:{generation}"`;
  ARQ refuses duplicates, and a duplicate is now reported as "already queued"
  instead of marking the import FAILED.
* Tests: `tests/attempts/test_submit_idempotency.py` (replay equality,
  key reuse 422, 5 concurrent duplicates never execute twice, bad key 400).

## 4. Locking and versioning (existing, verified)

| Race | Guard |
|---|---|
| Double start | unique `(studentId, examId)` + IntegrityError → return existing attempt |
| Submit vs submit / draft vs submit / auto-submit vs submit | `SELECT ... FOR UPDATE` on `StudentExam`, status check inside the lock |
| Stale draft overwrite | `draftRevision` monotonic sequence under the row lock |
| Concurrent grading writes | `_lock_attempt_for_grading` row lock + `MANUALLY_GRADED` terminal check |

## 5. Transaction boundaries

Attempt start/submit audit rows are now inserted with `record_audit_event(..., session=s)`
before `commit()`: no lost audit on crash between commit and audit, no audit
for a rolled-back attempt. Notifications for join-request decisions were
already in the business transaction.

## 6. Pagination

`GET /api/v1/students`: every filter is SQL (`ILIKE` with `%`/`_` escaped)
and results are ordered by `(rollNo, id)`. Optional keyset paging:
`?limit=50` → `X-Next-Cursor` / `Link: rel="next"`; `?cursor=` continues with
`(rollNo, id) > cursor`. Without `limit` the full scoped list is returned
(backward compatible) up to a hard cap of 5000. Before: all students in scope
loaded with three `selectinload`s and filtered in Python. Test:
`tests/student/test_student_pagination.py`.

## 7. Outbound resilience

`app/core/resilience.py`:

* `RetryPolicy(attempts=3, base=0.2s, cap=2s)` with full jitter; only for
  idempotent verbs (GET, DELETE, read-only POST marked `idempotent=True`) and
  only on `ConnectError`/`ConnectTimeout`/`RemoteProtocolError` or 502/503/504.
  Read timeouts are not retried (the request may have been processed).
* `Bulkhead("search-sphere", 16, acquire_timeout=5s)`: saturation fails fast
  with `503 DEPENDENCY_UNAVAILABLE` instead of queueing every coroutine.
* Search-Sphere client uses both; its existing per-call timeouts stay.
* Tests: `tests/unit/test_resilience.py`.

## 8. Error taxonomy

`app/core/errors.py`: `AppError(detail, code, headers)` with subclasses
`ValidationFailed(400)`, `NotAuthenticated(401)`, `PermissionDenied(403)`,
`NotFound(404)`, `Conflict(409)`, `IdempotencyConflict(409)`,
`RateLimited(429, Retry-After)`, `DependencyUnavailable(503)`. One handler
renders `{"detail", "code"}`. Client-error subclasses also subclass
`ValueError`, so the routers' existing `except ValueError → 400` blocks keep
working while modules migrate.

## 9. Logging, health, shutdown

* `LOG_FORMAT=json` → one JSON object per line with `ts, level, logger, msg,
  request_id` and structured extras (`http_method, path, status,
  duration_ms, client_ip` on access lines). `RequestIdFilter` adds the
  correlation id to every record, including library logs.
* Liveness `/health/live` never touches dependencies; readiness
  `/health/ready` requires Postgres, reports Redis, and returns 503 with
  `SHUTTING_DOWN` once shutdown begins.
* API: `uvicorn --timeout-graceful-shutdown 25` (within Render's 30 s).
  Worker: ARQ `job_completion_wait = 25`.

## 10. Index review (EXPLAIN ANALYZE)

Seeded copy on the test server: 40 schools, 1,000 classes, 1,000 teachers,
40,000 students, 2,000 exams, 80,000 attempts, 800,000 answers. Warm-cache
execution times:

| Query (as issued by the app) | Before | After | Change |
|---|---|---|---|
| `/students` school scope, keyset page | 36.0 ms, seq scan Student/Class/School | 0.53 ms | `Student(schoolId, rollNo, id)` |
| Student result history | 9.7 ms | 0.11 ms | `StudentExam(studentId, submittedAt)` |
| `school#principal_teacher` by school | seq scan Teacher | index scan | `Teacher(schoolId)` (grows with teachers) |
| `school#owner` by user | seq scan School | seq scan (40 rows; planner's choice) | `School(createdBy)` for scale |
| `exam#owner` by user, `class#assigned_teacher`, `attempt#owner` | 0.1–0.7 ms | unchanged | existing FK indexes suffice |
| Pending subjective answers for an exam | 1.1–1.7 ms | unchanged | `studentexam_examid_idx` + `studentexamanswer_studentexamid_idx` |

Migration: `prisma/migrations/20261130_authz_listing_indexes` (also applied
idempotently by `init_db`). Use `CREATE INDEX CONCURRENTLY` on large live
tables.

## 11. ReBAC engine cost

Measured by `tests/authz/test_rebac_cost.py` (SQL statement counter on the
engine, loaded CI machine, warm DB):

| Decision | Legacy | ReBAC |
|---|---|---|
| `resolve_staff_access` for a teacher | 2 statements | 7 statements before role pruning, 4 after (bound enforced: ≤ 4) |
| `exam#manage` over 50 exams, owner | 0 (pure function on preloaded rows) / N per-exam lookups in callers | 1 statement (union short-circuits on `owner`) |
| `exam#manage` over 50 exams, denied student | n/a | 5 statements (every branch once for all ids) |
| Same check again in the request | n/a | 0 (memoized until the next flush/commit) |

The extra statements are indexed point lookups (sub-millisecond on the
seeded copy); the gain is that every decision reads live assignments and
analytics no longer loops per exam.

## 12. Deploy notes

* No new tables or columns. The only schema change is four additive
  `CREATE INDEX IF NOT EXISTS` statements. On Vercel `init_db` is skipped, so
  apply `prisma/migrations/20261130_authz_listing_indexes/migration.sql`
  (ideally `CONCURRENTLY`) when convenient; the code does not depend on them.
* New settings all have safe defaults and tolerate malformed values; nothing
  added can refuse to boot. Set `TRUSTED_PROXY_HOPS` to match the platform
  (Render: 1; Vercel: leave unset, which means 1 because Vercel's edge
  overwrites `X-Forwarded-For`; without that every Vercel user would share
  one signup/login window).
