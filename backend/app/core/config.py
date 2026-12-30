"""Application settings.

All configuration comes from environment variables (or a local `.env` file
in development). Secrets are never hard-coded and never sent to clients.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- General -----------------------------------------------------------
    environment: Literal["development", "test", "production"] = "development"
    # Which deployment this is, for the pre-launch check and Admin → System (staging must use Chapa test keys).
    deployment_stage: Literal["staging", "production"] = "production"
    app_name: str = "Lisan AI Tutor API"
    # Public URL of the web app, used to build links in emails.
    web_base_url: str = "http://localhost:3000"
    # Public URL of this API (payment providers call it back here).
    api_base_url: str = "http://localhost:8000"

    # --- Database ----------------------------------------------------------
    # SQLite for local development; PostgreSQL in production (Railway sets DATABASE_URL).
    database_url: str = "sqlite:///./lisan_dev.db"

    # --- Sessions / cookies ------------------------------------------------
    session_cookie_name: str = "lisan_session"
    csrf_cookie_name: str = "lisan_csrf"
    session_ttl_hours: int = 24 * 7
    # Cookies are always Secure outside development.
    cookie_secure: bool | None = None

    # --- Secrets ------------------------------------------------------------
    # Used to encrypt 2-step verification secrets at rest. Required in production.
    # Generate with: python -c "import secrets; print(secrets.token_urlsafe(48))"
    secret_key: SecretStr = SecretStr("dev-only-insecure-secret-key-change-me")

    # --- Security policy ----------------------------------------------------
    require_staff_mfa: bool = True          # administrative permissions need 2-step verification
    reauth_window_minutes: int = 10         # sensitive parent settings need a recent password check
    booking_min_notice_hours: int = 2
    # --- Phone notifications (Firebase Cloud Messaging) --------------------------
    # The whole service-account JSON file from Firebase (Project settings → Service accounts → Generate new private
    # key), as one value. Without it, phone notifications are off and the app says so; notices still show in Lisan.
    fcm_service_account_json: SecretStr | None = None
    # --- Live video lessons (LiveKit: the MeliQ call server, with LiveKit Cloud as backup) ----------
    # CALLS_URL is the server's wss:// address. Key and secret come from the server's config (the secret is
    # at least 32 characters). Without them, "Join lesson" says video lessons are not available yet.
    calls_url: str = ""
    calls_api_key: str = ""
    calls_api_secret: SecretStr | None = None
    calls_backup_url: str = ""
    calls_backup_api_key: str = ""
    calls_backup_api_secret: SecretStr | None = None
    calls_join_early_minutes: int = 10      # the lesson room opens this long before the start
    calls_stay_after_minutes: int = 10      # and closes this long after the end
    # --- Payments (Chapa) -------------------------------------------------------
    # Secret key from the Chapa dashboard (test key starts with CHASECK_TEST-). Without it, payments are off.
    chapa_secret_key: SecretStr | None = None
    # The "secret hash" you set for webhooks in the Chapa dashboard.
    chapa_webhook_secret: SecretStr | None = None
    chapa_base_url: str = "https://api.chapa.co/v1"
    platform_fee_percent: int = 25          # Lisan keeps 25 %, the tutor earns 75 %
    full_refund_hours: int = 24             # student cancels at least this long before → full refund
    min_payout_birr: int = 100
    booking_max_days_ahead: int = 60
    min_self_signup_age: int = 13           # younger children are created by a parent
    adult_age: int = 18

    # --- Rate limits -------------------------------------------------------
    login_attempts_per_15min: int = 10
    signup_per_hour_per_ip: int = 20
    ai_messages_per_minute: int = 10
    # Platform-wide safety ceiling; each membership plan sets its own (lower or equal) daily limit.
    ai_messages_per_day: int = 1000
    ai_max_input_chars: int = 2000

    # --- AI providers (server-side only) -----------------------------------
    # Comma-separated fallback order. Providers without a key are skipped.
    ai_provider_order: str = "gemini,groq,openrouter,openai"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_api_key: SecretStr | None = None
    groq_model: str = "llama-3.3-70b-versatile"
    openrouter_api_key: SecretStr | None = None
    openrouter_model: str | None = None
    openai_api_key: SecretStr | None = None
    openai_model: str | None = None
    # Any OpenAI-compatible endpoint (e.g. a regional proxy or a local test server).
    openai_base_url: str = "https://api.openai.com/v1"
    ai_timeout_seconds: float = 30.0

    # --- File uploads ---------------------------------------------------------
    # Local directory for uploaded files (mount a Railway volume here in production).
    upload_dir: str = "./uploads"
    max_upload_mb: int = 50
    # ClamAV daemon for malware scanning (clamd INSTREAM). Empty = not configured.
    clamav_host: str = ""
    clamav_port: int = 3310
    # When true, uploads are rejected if no malware scanner is available.
    require_malware_scan: bool = False

    # --- Email -------------------------------------------------------------
    # "console" prints emails to the log and is refused in production.
    email_backend: Literal["console", "resend"] = "console"
    resend_api_key: SecretStr | None = None
    email_from: str = "Lisan AI Tutor <no-reply@example.com>"

    # --- CORS (only needed if the web app calls the API cross-origin) -------
    cors_origins: list[str] = Field(default_factory=list)
    # --- Rate limits shared by all API servers (optional; e.g. redis://default:pass@host:6379/0) ---
    rate_limit_redis_url: str | None = None
    # How many proxies in front of the API add themselves to X-Forwarded-For (Railway edge, the web
    # app's proxy…). 0 = use the direct connection address. Needed so per-IP limits see real visitors.
    # Check after deploying: Admin → Audit log shows the IP of your own sign-in. See docs/LAUNCH_CHECKLIST.md.
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)

    @field_validator("database_url")
    @classmethod
    def _normalize_postgres_url(cls, value: str) -> str:
        # Railway/Heroku style URLs use the legacy "postgres://" scheme.
        if value.startswith("postgres://"):
            value = "postgresql://" + value[len("postgres://"):]
        if value.startswith("postgresql://"):
            value = "postgresql+psycopg://" + value[len("postgresql://"):]
        return value

    @property
    def secure_cookies(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.environment == "production"

    def validate_for_production(self) -> None:
        """Fail fast on unsafe production configuration."""
        if self.environment != "production":
            return
        problems: list[str] = []
        if self.database_url.startswith("sqlite"):
            problems.append("DATABASE_URL must point to PostgreSQL in production")
        # Staging may run before there is a Resend key: emails (with their links) are then written to the log.
        if self.email_backend == "console" and self.deployment_stage != "staging":
            problems.append("EMAIL_BACKEND=console is not allowed in production")
        if self.secret_key.get_secret_value().startswith("dev-only") or len(self.secret_key.get_secret_value()) < 32:
            problems.append("SECRET_KEY must be set to a long random value in production")
        if self.email_backend == "resend" and not self.resend_api_key:
            problems.append("RESEND_API_KEY is required when EMAIL_BACKEND=resend")
        if self.chapa_secret_key and not self.chapa_webhook_secret:
            problems.append("CHAPA_WEBHOOK_SECRET is required when CHAPA_SECRET_KEY is set")
        if self.chapa_secret_key and not self.api_base_url.startswith("https://"):
            problems.append("API_BASE_URL must be the public https URL of the API when payments are on")
        if self.fcm_service_account_json:
            from app.services.push import parse_service_account

            try:
                parse_service_account(self.fcm_service_account_json.get_secret_value())
            except ValueError as e:
                problems.append(f"FCM_SERVICE_ACCOUNT_JSON: {e}")
        from app.services.calls import config_problems

        problems.extend(config_problems(self))
        if problems:
            raise RuntimeError("Unsafe production configuration: " + "; ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()
