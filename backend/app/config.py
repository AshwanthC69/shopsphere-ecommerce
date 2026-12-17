"""Environment-backed application settings with safe validation errors."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from dotenv import load_dotenv

BACKEND_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def load_backend_environment() -> None:
    """Load the project's backend env file without replacing process settings."""

    load_dotenv(dotenv_path=BACKEND_ENV_FILE, override=False)


load_backend_environment()


class ConfigurationError(ValueError):
    """Raised when a configured setting is invalid, without echoing its value."""


@dataclass(frozen=True, slots=True)
class Settings:
    app_name: str = "ShopSphere API"
    environment: str = "development"
    log_level: str = "INFO"
    database_url: str | None = None
    database_connect_timeout: int = 3
    supabase_url: str | None = None
    supabase_anon_key: str | None = None
    auth_timeout_seconds: int = 5
    reservation_seconds: int = 900
    frontend_origin: str = "http://localhost:5173"

    @classmethod
    def from_environment(cls) -> Settings:
        """Read settings from the process environment.

        DATABASE_URL is optional at process startup so liveness remains useful
        before credentials are configured. Readiness reports that state as
        unavailable; it never treats a missing URL as a healthy database.
        """

        app_name = os.getenv("APP_NAME", "ShopSphere API").strip()
        environment = os.getenv("APP_ENV", "development").strip().lower()
        log_level = os.getenv("LOG_LEVEL", "INFO").strip().upper()
        database_url = os.getenv("DATABASE_URL")
        timeout_text = os.getenv("DATABASE_CONNECT_TIMEOUT", "3")
        supabase_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/") or None
        supabase_anon_key = os.getenv("SUPABASE_ANON_KEY", "").strip() or None
        reservation_text = os.getenv("ORDER_RESERVATION_SECONDS", "900")
        frontend_origin_value = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").strip()

        if not app_name:
            raise ConfigurationError("APP_NAME must not be empty")
        if environment not in {"development", "test", "staging", "production"}:
            raise ConfigurationError("APP_ENV must be development, test, staging, or production")
        if log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ConfigurationError("LOG_LEVEL must be a standard logging level")
        try:
            timeout = int(timeout_text)
        except ValueError as exc:
            raise ConfigurationError("DATABASE_CONNECT_TIMEOUT must be a positive integer") from exc
        if timeout < 1 or timeout > 30:
            raise ConfigurationError("DATABASE_CONNECT_TIMEOUT must be between 1 and 30 seconds")
        try:
            reservation_seconds = int(reservation_text)
        except ValueError as exc:
            raise ConfigurationError("ORDER_RESERVATION_SECONDS must be a positive integer") from exc
        if reservation_seconds < 60 or reservation_seconds > 86400:
            raise ConfigurationError("ORDER_RESERVATION_SECONDS must be between 60 and 86400 seconds")

        if database_url:
            parsed = urlsplit(database_url)
            if parsed.scheme not in {"postgres", "postgresql"} or not parsed.hostname:
                raise ConfigurationError("DATABASE_URL must be a valid PostgreSQL connection URL")
            sslmode = parse_qs(parsed.query).get("sslmode", [""])[-1].lower()
        else:
            sslmode = ""

        if bool(supabase_url) != bool(supabase_anon_key):
            raise ConfigurationError("SUPABASE_URL and SUPABASE_ANON_KEY must be configured together")

        try:
            parsed_frontend_origin = urlsplit(frontend_origin_value)
            _ = parsed_frontend_origin.port
        except ValueError as exc:
            raise ConfigurationError("FRONTEND_ORIGIN must be a valid HTTP origin") from exc
        if (
            parsed_frontend_origin.scheme not in {"http", "https"}
            or not parsed_frontend_origin.hostname
            or parsed_frontend_origin.path not in {"", "/"}
            or parsed_frontend_origin.query
            or parsed_frontend_origin.fragment
            or parsed_frontend_origin.username
            or parsed_frontend_origin.password
        ):
            raise ConfigurationError("FRONTEND_ORIGIN must be a valid HTTP origin")
        frontend_origin = f"{parsed_frontend_origin.scheme}://{parsed_frontend_origin.netloc}"

        if supabase_url:
            parsed_supabase = urlsplit(supabase_url)
            if parsed_supabase.scheme not in {"https", "http"} or not parsed_supabase.hostname:
                raise ConfigurationError("SUPABASE_URL must be a valid HTTP URL")
            if environment == "production" and parsed_supabase.scheme != "https":
                raise ConfigurationError("SUPABASE_URL must use HTTPS in production")

        if environment == "production":
            if not database_url:
                raise ConfigurationError("DATABASE_URL is required in production")
            if sslmode not in {"require", "verify-ca", "verify-full"}:
                raise ConfigurationError("DATABASE_URL must require SSL in production")
            if not supabase_url or not supabase_anon_key:
                raise ConfigurationError("SUPABASE_URL and SUPABASE_ANON_KEY are required in production")
            if parsed_frontend_origin.scheme != "https":
                raise ConfigurationError("FRONTEND_ORIGIN must use HTTPS in production")

        return cls(
            app_name=app_name,
            environment=environment,
            log_level=log_level,
            database_url=database_url or None,
            database_connect_timeout=timeout,
            supabase_url=supabase_url,
            supabase_anon_key=supabase_anon_key,
            reservation_seconds=reservation_seconds,
            frontend_origin=frontend_origin,
        )
