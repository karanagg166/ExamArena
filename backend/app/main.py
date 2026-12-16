import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.types import ASGIApp, Receive, Scope, Send

from app.api.router import api_router
from app.core import database as db
from app.core.config import settings
from app.core.errors import AppError, app_error_handler, integrity_error_handler
from app.core.idempotency import IdempotencyMiddleware
from app.core.logging_config import configure_logging
from app.core.middleware import RequestCorrelationAndLoggingMiddleware
from app.core.redis import connect_redis, disconnect_redis
from app.sockets import socket_router

logger = logging.getLogger(__name__)


async def connect_with_retry(attempts: int = 5, base_delay: int = 2) -> None:
    """Attempt to connect to the database with simple backoff to handle transient failures."""

    for attempt in range(1, attempts + 1):
        try:
            await db.init_db()
            logger.info("✅ Database connected and initialized")
            return
        except Exception as exc:
            if attempt == attempts:
                raise

            wait = base_delay * attempt
            logger.warning(
                f"⚠️ Database connect attempt {attempt}/{attempts} failed: {exc}. "
                f"Retrying in {wait}s..."
            )
            await asyncio.sleep(wait)


async def ensure_db_schema_ready() -> None:
    """Ensure database connection and schema tables are initialized if needed."""
    if not os.getenv("VERCEL"):
        try:
            await connect_with_retry(attempts=1)
        except Exception as exc:
            logger.warning("ensure_db_schema_ready encountered error: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — startup and shutdown logic."""
    configure_logging(settings.LOG_FORMAT, settings.LOG_LEVEL)
    app.state.draining = False
    if not os.getenv("VERCEL"):
        try:
            await connect_with_retry()
        except Exception as exc:
            logger.warning("Database initialization failed during startup: %s", exc)
    else:
        logger.info("Running on Vercel serverless environment; skipping startup DDL migrations.")

    if os.getenv("VERCEL"):
        # The serverless lifespan can run before outbound sockets are available.
        app.state.redis_init_lock = asyncio.Lock()
    else:
        await initialize_redis()

    yield

    # Uvicorn has already stopped accepting and drained in-flight requests
    # (--timeout-graceful-shutdown); report not-ready while resources close.
    app.state.draining = True
    app.state.redis_init_lock = None
    if not os.getenv("VERCEL"):
        try:
            await db.close_db()
        except Exception:
            pass
        try:
            await disconnect_redis()
        except Exception:
            pass
        logger.info("🔌 Database and Redis disconnected")


async def initialize_redis() -> None:
    try:
        await asyncio.wait_for(connect_redis(), timeout=4.0)
    except Exception as exc:
        logger.warning("Redis initialization failed (%s)", type(exc).__name__)


class RedisStartupMiddleware:
    """Initialize the shared client before idempotency and authentication run."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] in ("http", "websocket"):
            state = scope["app"].state
            lock = getattr(state, "redis_init_lock", None)
            if lock is not None:
                async with lock:
                    if state.redis_init_lock is lock:
                        await initialize_redis()
                        state.redis_init_lock = None
        await self.app(scope, receive, send)


app = FastAPI(
    title="ExamArena API",
    description="Backend API for ExamArena",
    version="1.0.0",
    lifespan=lifespan,
)

# Innermost first: idempotency replays still get request ids and CORS headers.
app.add_middleware(IdempotencyMiddleware)
app.add_middleware(RedisStartupMiddleware)
app.add_middleware(RequestCorrelationAndLoggingMiddleware)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip().rstrip("/") for o in settings.ALLOWED_ORIGINS.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(IntegrityError, integrity_error_handler)


@app.exception_handler(Exception)
async def global_exception_handler(request, exc: Exception):
    logger.exception(f"Unhandled server exception on {request.url.path}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred on the server."},
    )


# Include routers
app.include_router(api_router)
app.include_router(socket_router)


@app.get("/")
def root():
    return {
        "message": "ExamArena Backend API",
        "environment": settings.ENVIRONMENT,
        "docs": "/docs",
    }


@app.head("/health", include_in_schema=False)
@app.head("/api/health", include_in_schema=False)
async def health_head():
    return Response(status_code=200)


@app.get("/health")
@app.get("/health/live")
@app.get("/api/health")
@app.get("/api/health/live")
async def health_live():
    """Liveness probe: returns 200 if the FastAPI application process is alive."""
    return {
        "status": "ok",
        "service": "exam-arena-api",
        "environment": settings.ENVIRONMENT,
        "git_commit": os.getenv("VERCEL_GIT_COMMIT_SHA") or os.getenv("GIT_COMMIT") or None,
        "deployment_id": os.getenv("VERCEL_DEPLOYMENT_ID"),
    }


@app.get("/health/ready")
@app.get("/ready")
@app.get("/api/health/ready")
@app.get("/api/ready")
async def health_ready():
    """Readiness probe: validates connectivity to PostgreSQL and Redis without side-effects.

    Bounded to 7.0s timeout to allow Neon scale-to-zero wake-up over TLS.
    Fails with HTTP 503 if any required dependency is unreachable.
    """
    import uuid

    from sqlalchemy import text

    req_id = str(uuid.uuid4())[:8]
    db_status = "unknown"
    redis_status = "unknown"
    errors: list[str] = []

    # 1. Bounded Database check (SELECT 1 only; no DDL schema mutations)
    try:
        async with asyncio.timeout(7.0):
            async with db.get_session() as session:
                result = await session.execute(text("SELECT 1"))
                if result.scalar() == 1:
                    db_status = "connected"
                else:
                    db_status = "unhealthy"
                    errors.append("DATABASE_UNEXPECTED_RESULT")
    except TimeoutError:
        db_status = "disconnected"
        errors.append("DATABASE_TIMEOUT")
    except Exception as exc:
        db_status = "disconnected"
        print(f"[/health/ready][{req_id}] Database check failed: {exc}")
        errors.append("DATABASE_UNAVAILABLE")

    # 2. Bounded Redis check (non-blocking for serverless availability)
    has_redis_cfg = bool(
        (settings.UPSTASH_REDIS_REST_URL and settings.UPSTASH_REDIS_REST_TOKEN)
        or (settings.REDIS_URL and not (settings.ENVIRONMENT == "production" and "localhost" in settings.REDIS_URL))
    )
    if has_redis_cfg:
        try:
            from app.core.redis import InMemoryRedisFallback, get_redis, redis_client

            async with asyncio.timeout(2.0):
                if redis_client is None:
                    await connect_redis()
                r = get_redis()
                if isinstance(r, InMemoryRedisFallback):
                    redis_status = "degraded"
                else:
                    pong = await r.ping()
                    redis_status = "connected" if pong else "unresponsive"
        except Exception as exc:
            print(f"[/health/ready][{req_id}] Redis check failed: {exc}")
            redis_status = "degraded"
    else:
        redis_status = "not_configured"

    # Database is the primary readiness prerequisite; Redis degraded/not_configured does not prevent core exam usage
    if getattr(app.state, "draining", False):
        errors.append("SHUTTING_DOWN")
    is_ready = db_status == "connected" and not getattr(app.state, "draining", False)
    resp_code = 200 if is_ready else 503
    return JSONResponse(
        status_code=resp_code,
        content={
            "status": "ready" if is_ready else "unready",
            "service": "exam-arena-api",
            "database": db_status,
            "redis": redis_status,
            "import_mode": "numbered_pdf" if settings.NEXT_PUBLIC_NUMBERED_PDF_IMPORTS else "worker",
            "request_id": req_id,
            "environment": settings.ENVIRONMENT,
            "errors": errors if errors else None,
        },
    )


@app.get("/health/worker")
@app.get("/api/health/worker")
async def health_worker():
    """Worker availability probe: validates ARQ worker heartbeat in Redis.

    Returns 200 if worker is active, 503 if inactive or Redis unreachable.
    """
    from app.imports.worker import check_worker_availability

    status_data = await check_worker_availability()
    resp_code = 200 if status_data.get("worker_available") else 503
    return JSONResponse(status_code=resp_code, content=status_data)
