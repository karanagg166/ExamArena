FROM python:3.11-slim AS base

COPY --from=ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d3904aad8d0bd010539001d36c8e2188b981e1334471a90c4a1d93bb490 /uv /uvx /usr/local/bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_NO_CACHE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_HTTP_TIMEOUT=100 \
    UV_HTTP_RETRIES=10 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    cmake \
    libpq-dev \
    ffmpeg libsm6 libxext6 \
    tesseract-ocr \
    tesseract-ocr-eng \
    libtesseract-dev \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

COPY ./backend/pyproject.toml ./backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# ── Dev Stage ─────────────────────────────────────────────────
FROM base AS dev
RUN uv sync --locked --no-install-project
COPY ./backend .
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# ── Production Stage ───────────────────────────────────────────
FROM base AS production
COPY ./backend .

ARG DATABASE_URL
ENV DATABASE_URL=$DATABASE_URL

EXPOSE 8000
# --timeout-graceful-shutdown: drain in-flight requests on SIGTERM before
# lifespan shutdown closes DB/Redis (Render sends SIGTERM, then SIGKILL at 30 s).
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --timeout-graceful-shutdown 25"]

# ── Worker Stage ───────────────────────────────────────────────
FROM base AS worker
COPY ./backend .

CMD ["python", "-m", "arq", "app.imports.worker.WorkerSettings"]
