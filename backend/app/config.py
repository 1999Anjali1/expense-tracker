"""App settings, read from environment variables or a .env file."""
from typing import Literal

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET_KEY = "dev-only-secret-key-change-me-in-production-0123456789"


class Settings(BaseSettings):
    app_name: str = "Expense Tracker API"
    database_url: str = "sqlite:///./expenses.db"
    cors_origins: list[str] = ["http://localhost:4200"]   # the Angular dev server

    # Used to sign login tokens. MUST be changed in production (set SECRET_KEY).
    secret_key: str = DEV_SECRET_KEY
    # Short-lived access token (sent as "Authorization: Bearer ...", kept only in memory)
    access_token_expire_minutes: int = 15
    # Long-lived refresh token (httpOnly cookie, rotated on every use)
    refresh_token_expire_days: int = 7

    # How often the background job adds due recurring expenses. 0 turns the job off.
    recurring_check_hours: float = 6

    # ---- Email ----
    # "console" prints emails in the server log (development and tests).
    # "brevo" sends them with Brevo's HTTP API (works on Render's free plan, where the
    # usual SMTP ports are blocked).
    # "gmail" sends them from the owner's Gmail, through a small Google Apps Script
    # (docs/EMAIL.md). No email company or own domain needed.
    email_backend: Literal["console", "brevo", "gmail"] = "console"
    gmail_script_url: str = ""                  # https://script.google.com/macros/s/.../exec
    gmail_script_secret: str = ""               # the same long password as in the script
    brevo_api_key: str = ""
    email_from: str = ""                        # a sender address verified in Brevo
    email_from_name: str = "Smart Expense Tracker"
    # The site address used in email links. Empty = take it from the request.
    app_url: str = ""
    reset_token_minutes: int = 30
    reminder_days_before: int = 3

    # Shared demo logins: others must not be able to lock them (password, 2FA, deleting)
    demo_emails: list[str] = ["demo@example.com", "partner@example.com"]

    # ---- Exchange rates (free, no key; daily rates since 2024) ----
    exchange_rates_urls: str = (
        "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@{day}/v1/currencies/{base}.json,"
        "https://{day}.currency-api.pages.dev/v1/currencies/{base}.json"
    )

    # ---- Reading receipts (OCR with Tesseract) ----
    ocr_languages: str = "eng"     # e.g. "eng+ara" if the Arabic language pack is installed

    # ---- Logs and error reporting ----
    log_format: Literal["text", "json"] = "text"   # json on the server, text on your computer
    log_level: str = "INFO"
    sentry_dsn: str = ""                           # empty = Sentry off
    sentry_environment: str = "development"
    sentry_traces_sample_rate: float = 0.0          # performance tracing (0 = off)
    # The running version. Render sets RENDER_GIT_COMMIT automatically.
    release: str = Field(default="", validation_alias=AliasChoices("RELEASE",
                                                                   "RENDER_GIT_COMMIT"))

    # ---- Login protection ----
    login_window_minutes: int = 15
    login_max_failures_per_email: int = 5    # wrong passwords for one account in the window
    login_max_failures_per_ip: int = 20      # wrong passwords from one address in the window
    # How many proxies sit in front of the app and add to X-Forwarded-For (Render: 1).
    # 0 = use the direct connection address; the per-IP limit is skipped if a proxy header
    # is present but not trusted, because anyone can fake that header.
    trusted_proxy_hops: int = 0

    model_config = SettingsConfigDict(env_file=".env")

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, url: str) -> str:
        """Hosting providers give 'postgres://' URLs; SQLAlchemy also needs the driver."""
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url

    def check_for_production(self) -> None:
        """Refuse to start with a secret key that anyone can read on GitHub: with it, a stranger
        could sign a login token for any user. SQLite means a developer's own computer."""
        weak = self.secret_key in (DEV_SECRET_KEY, "change-me") or len(self.secret_key) < 32
        if weak and not self.database_url.startswith("sqlite"):
            raise RuntimeError("Set SECRET_KEY to a random value of at least 32 characters")


settings = Settings()
