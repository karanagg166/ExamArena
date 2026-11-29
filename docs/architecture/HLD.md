# ExamArena backend: high-level design

## Context

```mermaid
flowchart LR
    B[Browser<br/>Next.js on Vercel] -- HTTPS JSON + cookie JWT --> LB[Render load balancer]
    B -- Socket.IO --> LB
    LB --> API[FastAPI API<br/>uvicorn, N instances]
    API --> PG[(PostgreSQL / Neon)]
    API --> R[(Redis / Upstash)]
    API -- enqueue --> R
    W[ARQ worker] -- dequeue --> R
    W --> PG
    API -- HTTPS --> SS[Search-Sphere RAG]
    API -- HTTPS --> LLM[Groq / Gemini / Cohere<br/>via app/ai gateway]
    W -- HTTPS --> LLM
    API -- HTTPS --> CDN[Cloudinary]
```

| Component | Responsibility | State |
|---|---|---|
| API (FastAPI) | Auth, schools/classes, exams, attempts, grading, analytics, materials, imports (HTTP + Socket.IO) | Stateless; any instance serves any request |
| PostgreSQL | Source of truth for every entity, authorization facts and audit log | Durable |
| Redis | Shared rate-limit windows, idempotency records, ARQ queue + worker heartbeat, caches | Ephemeral, rebuildable |
| ARQ worker | Question / answer-key import extraction (OCR + LLM), retries | Stateless |
| Search-Sphere | Course-material indexing and retrieval | External |

## Request path

```mermaid
sequenceDiagram
    participant C as Client
    participant CORS as CORSMiddleware
    participant RC as Correlation middleware
    participant ID as Idempotency middleware
    participant R as Router
    participant RB as casbin RBAC
    participant Z as ReBAC engine
    participant DB as Postgres
    C->>CORS: request (+Idempotency-Key)
    CORS->>RC: request id, trusted client IP, security headers
    RC->>ID: replay / reserve key (Redis SET NX)
    ID->>R: handler
    R->>RB: role may do action?
    R->>Z: user has object#permission?
    Z->>DB: relation views (IN-batched, memoized per session)
    R->>DB: business transaction (row lock, state check, audit row)
    R-->>C: JSON {detail, code?}
```

## Cross-cutting concerns

| Concern | Design | Code |
|---|---|---|
| Authorization | casbin for role→action; Zanzibar-style ReBAC for user→object, relations derived from tables | `core/rbac.py`, `core/authz/` ([AUTHZ.md](AUTHZ.md)) |
| Tenant isolation | Every school-scoped decision goes through ReBAC relations rooted at `school` | `examarena.zed` |
| Abuse limits | Sliding windows in Redis (Lua), per-process fallback: login per client+account, per account, signup per client, exam access password per (student, exam) | `core/rate_limit.py` |
| Client IP | `X-Forwarded-For` ignored unless `TRUSTED_PROXY_HOPS`/`TRUSTED_PROXY_CIDRS`; Render sets 1 hop | `core/client_ip.py` |
| Idempotency | `Idempotency-Key` on submit, grading writes, import create/confirm; deterministic ARQ job ids | `core/idempotency.py` |
| Concurrency | `SELECT ... FOR UPDATE` on the attempt row for submit, draft save, grading; unique (student, exam) for start; draft revision sequence | `attempts/crud.py`, `grading/crud.py` |
| Side effects | Audit rows for attempt start/submit are written in the business transaction | `attempts/crud.py` |
| Errors | `AppError` taxonomy → `{detail, code}` with stable codes and HTTP mapping | `core/errors.py` |
| Outbound calls | Bounded timeouts, jittered retries for idempotent calls only, bulkhead per dependency | `core/resilience.py` |
| Observability | Request id on every log line, JSON logs (`LOG_FORMAT=json`), structured access log fields, audit log table | `core/logging_config.py`, `core/middleware.py` |
| Health | `/health/live` (process), `/health/ready` (DB required, Redis reported, 503 while draining), `/health/worker` (ARQ heartbeat) | `main.py` |
| Shutdown | uvicorn `--timeout-graceful-shutdown 25` drains requests before lifespan closes pools; ARQ `job_completion_wait=25` lets running imports finish, the rest are retried | `backend.Dockerfile`, `imports/worker.py` |

## Attempt lifecycle

```mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: POST /attempts/start<br/>(published, same school, access password,<br/>unique student+exam)
    IN_PROGRESS --> IN_PROGRESS: PUT /draft (row lock, revision)
    IN_PROGRESS --> GRADED: submit, objective only
    IN_PROGRESS --> SUBMITTED: submit, has subjective
    IN_PROGRESS --> EXPIRED: deadline + 1 min grace passed<br/>(drafts scored)
    IN_PROGRESS --> SUBMITTED: proctoring warning limit<br/>(server auto-submit)
    SUBMITTED --> GRADED: last pending answer graded
    EXPIRED --> EXPIRED: graded answers update score
```

## Decisions and trade-offs

* **ReBAC in process, not a SpiceDB cluster.** Zero cost, no new service, no
  tuple sync: relations are SQL views over the source tables, so decisions are
  always current. The schema is SpiceDB-compatible and a disabled-by-default
  adapter exists for when a central authz service is worth running.
* **Redis optional by design.** Every Redis use degrades: rate limits fall back
  to per-process windows, idempotency to per-process memory, the queue to
  in-process tasks only when explicitly allowed. Postgres is the only hard
  dependency, which is what readiness checks.
* **No transactional outbox table.** The only after-commit side effects were
  audit inserts into the same database, so the fix is writing them in the
  same transaction (no relay needed). Notifications were already inserted in
  the business transaction, and the import queue's failure path is recorded
  on the import row with an explicit retry endpoint. An outbox table becomes
  worthwhile when a message broker or webhooks are added.
* **Keyset over offset pagination** for growing lists (`/students`); ranked
  analytics leaderboards stay computed per class (bounded by class size) since
  rank needs the whole class.
