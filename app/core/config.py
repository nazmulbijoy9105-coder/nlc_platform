import os
from functools import lru_cache
from typing import List
from urllib.parse import urlsplit

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.db_url import is_render_runtime

_RENDER_RUNTIME = is_render_runtime(os.environ)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore",
    )

    aws_key_id: str | None = None
    aws_secret: str | None = None
    ses_region: str | None = None
    email_from: str | None = None
    whatsapp_enabled: bool = False
    whatsapp_api_token: str | None = None
    s3_backup_bucket: str | None = None
    PROJECT_NAME: str = "NLC Platform"
    app_version: str = "2.2.0"
    is_production: bool = True
    environment: str = "production"
    
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "production")
    PORT: int = int(os.getenv("PORT", "8000"))

    # CRITICAL: Live URLs
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "https://nlc-frontend.vercel.app")
    ALLOWED_ORIGINS: str = "https://nlc-frontend.vercel.app"
    ALLOW_PUBLIC_SIGNUP: bool = False
    ALLOWED_ORIGINS: str = "https://nlc-frontend.vercel.app"
    METRICS_ENABLED: bool = False
    BACKEND_URL: str = os.getenv("BACKEND_URL", "https://nlc-platform.onrender.com")

    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")  # privileged migration/maintenance connection
    APP_DATABASE_URL: str = os.getenv("APP_DATABASE_URL", "")  # non-BYPASSRLS runtime connection
    # Render is a deployment runtime even if ENVIRONMENT is omitted or
    # incorrectly set. Never let an environment override disable RLS-role
    # enforcement for an API or worker running on Render.
    REQUIRE_RLS_APP_ROLE: bool = (
        True
        if _RENDER_RUNTIME
        or os.getenv("ENVIRONMENT", "production").strip().lower() in {"prod", "production"}
        else os.getenv("REQUIRE_RLS_APP_ROLE", "false").strip().lower() == "true"
    )

    @model_validator(mode="after")
    def enforce_deployment_rls_role(self):
        # BaseSettings may load REQUIRE_RLS_APP_ROLE from the environment and
        # override its class default. Reassert the invariant after env parsing.
        if (
            _RENDER_RUNTIME
            or self.ENVIRONMENT.strip().lower() in {"prod", "production"}
        ):
            self.REQUIRE_RLS_APP_ROLE = True
        return self

    @property
    def is_production_runtime(self) -> bool:
        return _RENDER_RUNTIME or self.ENVIRONMENT.strip().lower() in {"prod", "production"}

    def _runtime_database_url(self) -> str:
        """Resolve only the application connection; never leak migration credentials."""
        app_url = self.APP_DATABASE_URL.strip()
        if not app_url:
            if self.REQUIRE_RLS_APP_ROLE:
                raise RuntimeError(
                    "APP_DATABASE_URL is required for the runtime database; "
                    "DATABASE_URL is reserved for migrations/maintenance."
                )
            app_url = self.DATABASE_URL.strip()
        if not app_url:
            raise RuntimeError("No runtime database URL is configured.")
        return app_url

    @property
    def ASYNC_DATABASE_URL(self) -> str:
        # Backwards-compatible runtime alias. Alembic resolves its own
        # MIGRATION_DATABASE_URL and must not consume this application setting.
        url = self._runtime_database_url()
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+asyncpg://", 1)
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url

    @property
    def ASYNC_APP_DATABASE_URL(self) -> str:
        """Return the restricted application connection URL.

        Production and Render must never use DATABASE_URL as a runtime
        fallback because it may hold migration/maintenance privileges.
        """
        url = self.APP_DATABASE_URL.strip()

        is_production_runtime = (
            _RENDER_RUNTIME
            or self.ENVIRONMENT.strip().lower() in {"prod", "production"}
        )

        if not url:
            if is_production_runtime:
                raise RuntimeError(
                    "APP_DATABASE_URL is required for production runtime access; "
                    "DATABASE_URL must never be used as a runtime fallback."
                )

            # Development-only compatibility fallback.
            url = self.DATABASE_URL.strip()

        url = self._runtime_database_url()
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+asyncpg://", 1)
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+asyncpg://", 1)

        return url

    @property
    def SYNC_DATABASE_URL(self) -> str:
        url = self._runtime_database_url()
        if "+asyncpg" in url:
            return url.replace("+asyncpg", "", 1)
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql://", 1)
        return url

    # JWT
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Admin
    ADMIN_EMAIL: str = os.getenv("ADMIN_EMAIL", "")
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "")
    AUDIT_RETENTION_DAYS: int = int(os.getenv("AUDIT_RETENTION_DAYS", "2555"))  # 7 years per Bangladesh Companies Act
    ADMIN_FIRST_NAME: str = os.getenv("ADMIN_FIRST_NAME", "System")
    ADMIN_LAST_NAME: str = os.getenv("ADMIN_LAST_NAME", "Admin")

    # Redis
    aws_s3_bucket: str = ""
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "ap-southeast-1"
    # Dedicated Redis endpoint for Redis-backed features such as auth throttling.
    # Keep it separate from CELERY_BROKER_URL, which may use AMQP or another
    # non-Redis transport.
    REDIS_URL: str = ""
    # Backwards-compatible Celery/Redis URL alias used by existing worker code.
    redis_url: str = (
        os.getenv("CELERY_BROKER_URL")
        or os.getenv("REDIS_URL")
        or ""
    )
    CELERY_BROKER_URL: str = ""
    CELERY_RESULT_BACKEND: str = ""

    # Uploads & AI
    UPLOAD_DIR: str = "/tmp/uploads"
    MAX_UPLOAD_SIZE_MB: int = 25
    ai_provider: str = os.getenv("AI_PROVIDER", "groq")
    ai_key: str = os.getenv("AI_KEY", os.getenv("GROQ_API_KEY", ""))

    # FIX 3: Read allowed_origins from Environment Variable
    # This allows you to control it via Render Dashboard
    @property
    def allowed_origins(self) -> List[str]:
        origins = [origin.strip().rstrip("/") for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]
        origins_str = self.ALLOWED_ORIGINS
        origins = [origin.strip().rstrip("/") for origin in origins_str.split(",") if origin.strip()]
        if self.is_production_runtime:
            if not origins:
                raise RuntimeError("ALLOWED_ORIGINS must contain at least one exact HTTPS origin in production.")
            for origin in origins:
                from urllib.parse import urlsplit
                parsed = urlsplit(origin)
                if (
                    parsed.scheme != "https" or not parsed.netloc
                    or parsed.path or parsed.query or parsed.fragment or "*" in origin
                parsed = urlsplit(origin)
                if (
                    parsed.scheme != "https"
                    or not parsed.netloc
                    or parsed.path
                    or parsed.query
                    or parsed.fragment
                    or "*" in origin
                ):
                    raise RuntimeError(
                        "Production ALLOWED_ORIGINS entries must be exact HTTPS origins without paths or wildcards."
                    )
        return origins

    @property
    def super_admin_ip_whitelist(self) -> List[str]:
        raw = os.getenv("SUPER_ADMIN_IP_WHITELIST", "")
        return [ip.strip() for ip in raw.split(",") if ip.strip()]


    # Rule engine
    rule_engine_version: str = "2.1"
    max_login_attempts: int = 5
    lockout_minutes: int = 30
    max_page_size: int = 100


@lru_cache
def get_settings() -> Settings:
    return Settings()

settings = get_settings()
