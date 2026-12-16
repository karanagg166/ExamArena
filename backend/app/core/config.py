import logging

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    ENVIRONMENT: str = "development"
    DATABASE_URL: str = ""
    ALLOWED_ORIGINS: str = "http://localhost:3000,https://exam-arena-mu.vercel.app"
    OPENAI_API_KEY: str | None = None
    REDIS_URL: str = "redis://localhost:6379/0"
    UPSTASH_REDIS_REST_URL: str | None = None
    UPSTASH_REDIS_REST_TOKEN: str | None = None
    STREAM_APP_ID: str = ""
    STREAM_API_KEY: str = ""
    STREAM_API_SECRET: str = ""
    COHERE_API_KEY: str | None = None
    COHERE_MODEL: str = "command-r-08-2024"
    CLOUDINARY_APIKEY: str | None = None
    CLOUDINARY_APISECRET: str | None = None
    CLOUDINARY_CLOUDNAME: str | None = None
    FILE_STORAGE_PROVIDER: str = "local"
    QUESTION_IMPORT_MAX_FILE_MB: int = 15
    QUESTION_IMPORT_STORAGE_PATH: str = "uploads/question_imports"
    QUESTION_IMPORT_MAX_RETRIES: int = 3
    QUESTION_IMPORT_TIMEOUT_SECONDS: float = 60.0
    ANSWER_KEY_IMPORT_MAX_FILE_MB: int = 15
    ANSWER_KEY_IMPORT_STORAGE_PATH: str = "uploads/answer_key_imports"
    ANSWER_KEY_IMPORT_MAX_RETRIES: int = 3
    ANSWER_KEY_IMPORT_TIMEOUT_SECONDS: float = 60.0
    ALLOW_IN_PROCESS_IMPORT_FALLBACK: bool = False
    NEXT_PUBLIC_NUMBERED_PDF_IMPORTS: bool = False
    COHERE_STUB_MODE: bool = False
    WORKER_SERVICE_NAME: str = "exam-arena-worker"

    # Multi-provider AI agent layer (see app/ai/providers and docs/ai-agents.md)
    GROQ_API_KEY: str | None = None
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    GOOGLE_API_KEY: str | None = None
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-3.1-flash-lite"
    # auto: stub when COHERE_STUB_MODE or ENVIRONMENT is ci/test, else live providers
    AI_PROVIDER_MODE: str = "auto"
    AI_PROVIDER_ORDER: str = "groq,gemini,cohere"
    AI_REQUEST_TIMEOUT_SECONDS: float = 12.0
    AI_MAX_RETRIES: int = 1
    AI_BREAKER_FAILURES: int = 3
    AI_BREAKER_COOLDOWN_SECONDS: float = 60.0
    AI_AGENT_MAX_STEPS: int = 4
    AI_AGENT_MAX_TOKENS: int = 16000
    AI_AGENT_TIMEOUT_SECONDS: float = 45.0
    AI_MAX_INPUT_CHARS: int = 4000
    AI_USER_REQUESTS_PER_MINUTE: int = 12
    AI_USER_DAILY_TOKEN_BUDGET: int = 150000
    LANGSMITH_API_KEY: str | None = None
    # Strings so an empty value in .env never breaks settings loading.
    LANGSMITH_TRACING: str = ""
    LANGSMITH_PROJECT: str = "exam-arena"
    LANGSMITH_ENDPOINT: str = ""

    # Search-Sphere RAG Microservice Integration
    SEARCH_SPHERE_URL: str = "http://localhost:8000"
    SEARCH_SPHERE_API_KEY: str | None = None
    SEARCH_SPHERE_CLIENT_ID: str = "exam_arena"
    SEARCH_SPHERE_TIMEOUT_SECONDS: float = 30.0
    SEARCH_SPHERE_ANSWER_TIMEOUT_SECONDS: float = 55.0

    # Client IP derivation behind reverse proxies (see app/core/client_ip.py).
    # 0 = ignore X-Forwarded-For entirely (safe default). On Render, which puts
    # exactly one load balancer in front of the service, set this to 1.
    # Unset: 1 on Vercel (its edge overwrites X-Forwarded-For with the client
    # IP), else 0.
    TRUSTED_PROXY_HOPS: int | None = None
    # Optional comma-separated CIDRs of trusted proxies. When set, the forwarded
    # chain is honoured only if the direct peer is inside one of them.
    TRUSTED_PROXY_CIDRS: str = ""

    # Credential/abuse limits (shared across workers through Redis).
    LOGIN_MAX_FAILURES_PER_CLIENT: int = 10
    LOGIN_MAX_FAILURES_PER_ACCOUNT: int = 25
    SIGNUP_MAX_PER_CLIENT: int = 20
    EXAM_ACCESS_MAX_FAILURES: int = 5
    EXAM_ACCESS_WINDOW_SECONDS: int = 900

    # ReBAC backend: "local" (in-process engine over existing tables) or
    # "spicedb" (optional authzed client; requires SPICEDB_ENDPOINT/TOKEN).
    AUTHZ_BACKEND: str = "local"
    SPICEDB_ENDPOINT: str | None = None
    SPICEDB_TOKEN: str | None = None
    SPICEDB_INSECURE: bool = False

    LOG_FORMAT: str = "text"  # "json" for structured logs
    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"), env_file_encoding="utf-8", extra="ignore"
    )

    @field_validator(
        "TRUSTED_PROXY_HOPS",
        "LOGIN_MAX_FAILURES_PER_CLIENT",
        "LOGIN_MAX_FAILURES_PER_ACCOUNT",
        "SIGNUP_MAX_PER_CLIENT",
        "EXAM_ACCESS_MAX_FAILURES",
        "EXAM_ACCESS_WINDOW_SECONDS",
        mode="before",
    )
    @classmethod
    def tolerate_bad_int(cls, v, info):
        """Never refuse to boot over a malformed tuning knob: use the default."""
        try:
            return int(v)
        except (TypeError, ValueError):
            return cls.model_fields[info.field_name].default

    @field_validator("REDIS_URL", mode="before")
    @classmethod
    def normalize_redis_url(cls, v: str | None) -> str | None:
        if not v:
            return v
        v_str = str(v).strip()
        if not v_str:
            return v_str
        if not v_str.startswith(("redis://", "rediss://", "unix://")):
            return f"redis://{v_str}"
        return v_str

    @model_validator(mode="after")
    def validate_production_secret_key(self) -> "Settings":
        if self.ENVIRONMENT.lower() == "production":
            weak = {"", "secret", "dev-secret", "changeme"}
            if self.SECRET_KEY.strip() in weak or len(self.SECRET_KEY.strip()) < 32:
                # Warn instead of refusing to boot: a hard failure took the
                # production API down on a deployment whose key predates this
                # check. Rotate SECRET_KEY (>= 32 random chars) to clear this.
                logging.getLogger("app.core.config").warning(
                    "SECURITY WARNING: production SECRET_KEY is shorter than 32 "
                    "characters or a known default; JWTs can be forged. Rotate it."
                )
        return self


settings = Settings()
