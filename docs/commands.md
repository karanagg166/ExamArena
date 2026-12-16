# Docker + Prisma + Lint Commands

For the operator-only synthetic school/login bootstrap, use the private dry-run
and reviewed apply commands in [SYNTHETIC_RELEASE_FIXTURES.md](SYNTHETIC_RELEASE_FIXTURES.md).
The development setup/seed below must not be used against production.

Use this guide to run the full stack with Docker and manage Prisma from backend only.

## 0. Quick Setup (Automated)

To easily start the services, configure the database, and seed it with test accounts (Admin, Principal, Teacher, Student), simply run the automated setup script from the project root:

```bash
./setup.sh
```

## 0.1 Where To Run Commands

Run all commands from project root:

`/Users/karanagg/Desktop/Projects/exam-arena`

If you run commands from another folder, Docker Compose may not find `docker-compose.yml`.

## 1. Validate Setup (Before Starting)

Validate compose file syntax:

```bash
docker compose config
```

See current status of containers:

```bash
docker compose ps
```

Check logs if something fails:

```bash
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f db
```

## 2. Build Images (When To Use)

Use build when:
- Dockerfiles changed
- `requirements.txt` changed
- base dependencies changed

Build all services:

```bash
docker compose build
```

Build only backend:

```bash
docker compose build backend
```

Rebuild without cache (if build is stuck/corrupted):

```bash
docker compose build --no-cache
```

## 3. Start Services (up / up -d)

Start and keep terminal attached (best for debugging):

```bash
docker compose up
```

Start in background (`-d` = detached mode):

```bash
docker compose up -d
```

Start specific services only:

```bash
docker compose up -d db redis
docker compose up -d backend frontend
```

Build and start in one command:

```bash
docker compose up --build
docker compose up -d --build
```

## 4. Stop vs Down (When To Use)

Stop containers but keep them for quick restart:

```bash
docker compose stop
```

Start again after stop:

```bash
docker compose start
```

Stop and remove containers/networks (keeps named volumes):

```bash
docker compose down
```

Full cleanup including volumes (deletes local DB data):

```bash
docker compose down -v
```

Use `down -v` only when you intentionally want a fresh database.

## 5. Restart / Recreate Quick Commands

Restart one service:

```bash
docker compose restart backend
```

Recreate backend after compose/env changes:

```bash
docker compose up -d --force-recreate backend
```

## 6. Run Commands Inside Containers (exec)

Backend shell:

```bash
docker compose exec backend sh
```

Frontend shell:

```bash
docker compose exec frontend sh
```

Database shell:

```bash
docker compose exec db psql -U ${POSTGRES_USER:-postgres} -d ${POSTGRES_DB:-exam_arena}
```

## 7. Prisma Commands (Backend Only)

Because Prisma is backend-only now, run Prisma from backend container.

Generate Python Prisma client:

```bash
docker compose exec backend prisma generate --generator pyclient
```

Push schema to database:

```bash
docker compose exec backend prisma db push 
```

Force reset and push schema (destructive):

```bash
docker compose exec backend prisma db push --force-reset
```

format schema
```bash
docker compose exec backend prisma format
```

Pull current database schema into `prisma/schema.prisma`:

```bash
docker compose exec backend prisma db pull
```

Open Prisma Studio (from backend container):

```bash
docker compose exec backend prisma studio --port 5555
```

If Studio is not reachable from browser, map `5555:5555` under backend ports in `docker-compose.yml`.

## 8. Backend Lint + Type Commands (FastAPI)

### Check lint errors (Ruff):

```bash
docker compose exec backend ruff check app/
```

### Fix lint errors automatically (Ruff):

```bash
docker compose exec backend ruff check app/ --fix
```

### Check formatting errors (Black):

```bash
docker compose exec backend black --check app/
```

### Fix formatting errors automatically (Black):

```bash
docker compose exec backend black app/
```

### Check type errors (mypy):

```bash
docker compose exec backend mypy app/
```

Type errors cannot be auto-fixed — mypy tells you what is wrong and you fix them manually.

### Run all three in order (recommended before every push):

```bash
docker compose exec backend black app/
docker compose exec backend ruff check app/ --fix
docker compose exec backend mypy app/
```

## 9. Frontend Lint + Type Commands (Next.js)
# Check lint errors (ESLint)
docker compose exec frontend pnpm lint

# Fix lint errors automatically (ESLint)
docker compose exec frontend pnpm lint --fix

# Check formatting errors (Prettier)
docker compose exec frontend pnpm exec prettier --check src/

# Fix formatting errors automatically (Prettier)
docker compose exec frontend pnpm exec prettier --write src/

# Check type errors (TypeScript)
docker compose exec frontend pnpm exec tsc --noEmit

# Run all three in order (recommended before every push)
docker compose exec frontend pnpm exec prettier --write src/
docker compose exec frontend pnpm lint --fix
docker compose exec frontend pnpm exec tsc --noEmit

## 10. Recommended Daily Flow
1. docker compose up -d
2. docker compose ps
3. Run your code changes
4. If Prisma schema changed:
   docker compose exec backend prisma db push
   docker compose exec backend prisma generate --generator pyclient
5. Before pushing code, run lint + type checks:
   # Backend (Python / FastAPI)
   docker compose exec backend black app/
   docker compose exec backend ruff check app/ --fix
   docker compose exec backend mypy app/
   docker compose exec backend pytest -v

   # Frontend (Next.js / pnpm)
   docker compose exec frontend pnpm exec prettier --write src/
   docker compose exec frontend pnpm lint --fix
   docker compose exec frontend pnpm exec tsc --noEmit
   docker compose exec frontend pnpm test:run
6. Check logs if needed:
   docker compose logs -f backend
7. End work with docker compose stop (or docker compose down if you want cleanup)

## 11. Makefile & Test Commands

There are two Makefiles in the project. Each command and what it does is listed below.

---

### `Makefile` — Base CI & Local Dev

```bash
make ci
```
Runs the full pipeline before pushing code — builds Docker images, starts containers, waits for backend to be healthy, initializes database schema, runs pytest test suite, then stops everything.

```bash
make test
```
Runs backend pytest tests inside the container.

```bash
make test-frontend
```
Runs frontend Vitest tests inside the frontend container.

```bash
make db-push
```
Initializes SQLAlchemy database tables.

```bash
make up
```
Starts all services in the background (`docker compose up -d`).

```bash
make down
```
Stops and removes all running containers (`docker compose down`).

---

### `Makefile.Full-ci` — Strict Production Pipeline

```bash
make -f Makefile.Full-ci ci
```
Runs full production-grade gate: Docker build -> Health check -> Ruff & Black lint -> ESLint & Prettier lint -> Mypy & TypeScript type checks -> Database schema init -> Pytest & Vitest test suites -> Clean teardown.

---

### Audit Logging & Access Traceability

- **Audit Query Endpoint:** `GET /api/v1/audit/logs` (Requires `ADMIN` or `PRINCIPAL` role)
  - Query params: `action`, `resource_type`, `resource_id`, `actor_id`, `status`, `limit`, `offset`
- **Request Correlation:** All incoming/outgoing HTTP requests carry and propagate `X-Request-ID`.
- **Proctoring Violation Auditing:** `POST /api/v1/attempts/{attempt_id}/proctoring-violation`

---

### Quick reference — which command to use

| Situation | Command |
|---|---|
| Quick check before push | `make ci` |
| Full strict CI (lint + types + tests) | `make -f Makefile.Full-ci ci` |
| Run all backend tests | `make test` or `docker compose exec backend pytest -v` |
| Run all frontend unit tests | `pnpm test:run` or `docker compose exec frontend pnpm test:run` |
| Run E2E Playwright tests | `pnpm test:e2e` |
| Auto-format code | `make -f Makefile.Full-ci format` |
| Start dev environment | `make up` |
| Stop dev environment | `make down` |

## 12. Project Structure

View your project structure (excluding noise folders):

```bash
tree -I 'node_modules|.next|__pycache__|.git|.venv|*.pyc|postgres_data|generated' --dirsfirst
```

## 13. Persistent ARQ Worker & Health Probes

### Topology
`Vercel API -> Shared Redis Queue ('arq:queue') -> Persistent ARQ Worker -> PostgreSQL & Shared Storage`

### Worker Commands

Start worker in Docker:
```bash
docker compose up -d worker
```

Run worker locally:
```bash
python -m arq app.imports.worker.WorkerSettings
```

### Health & Readiness Probes

| Endpoint | Method | Scope | Success | Failure |
|---|---|---|---|---|
| `/health/live` (`/api/health/live`) | GET | Process Liveness | `200 {"status": "ok"}` | 500 |
| `/health/ready` (`/api/health/ready`) | GET | DB & Redis Connectivity | `200 {"status": "ready"}` | `503` with error details |
| `/health/worker` (`/api/health/worker`) | GET | ARQ Worker Heartbeat | `200 {"worker_available": true}` | `503` with heartbeat age / error |

### Worker Integration Tests

Run dedicated worker integration test suites:
```bash
PYTHONPATH=backend REDIS_URL=redis://localhost:6379/0 pytest backend/tests/integration/test_worker_queue_lifecycle.py backend/tests/integration/test_worker_recovery_and_idempotency.py backend/tests/integration/test_both_document_paths.py
```

### Production Hosting Status & Dispatch Policy

- The web API runs on Vercel Serverless. Because serverless runtimes terminate upon request resolution, persistent workers must run on container infrastructure (Docker Compose locally, GitHub Actions CI, or Railway / Render in cloud).
- When a worker heartbeat is missing or stale (>60s) in production, document imports fail-fast with HTTP 503 `WORKER_UNAVAILABLE` with an actionable message and retry affordance in the UI.
- Deploying the persistent worker to cloud container infrastructure (e.g. Railway or Render) requires valid cloud authentication credentials.

### Numbered PDF imports

Set `NEXT_PUBLIC_NUMBERED_PDF_IMPORTS=true` for both the Next.js build and the API runtime, then redeploy. Check that `/api/health/ready` reports `import_mode` as `numbered_pdf`. This mode reads selectable text during the upload request and keeps the existing storage, teacher review and confirmation steps. It needs no model key or queue. It does not restore shared Redis features or the separate worker health check.

Use a single-column PDF up to 3 MB and 12 pages. Number up to 100 items consecutively from 1. Put each question or answer on its own line starting with `1.`, `2.` and so on. Put choices on separate lines starting with `A.`, `B.` and so on. Try `public/samples/questions.pdf` in a new draft exam. Confirm the questions before importing `public/samples/answers.pdf`. Check the draft carefully before confirming each import.

Scans and images need the original extraction pipeline. Restore its queue, worker and model credentials before switching the flag back to `false` and rebuilding.
