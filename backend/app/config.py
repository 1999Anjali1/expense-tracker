"""App settings, read from environment variables or a .env file."""
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Expense Tracker API"
    database_url: str = "sqlite:///./expenses.db"
    cors_origins: list[str] = ["http://localhost:4200"]   # the Angular dev server

    # Used to sign login tokens. MUST be changed in production (set SECRET_KEY).
    secret_key: str = "dev-only-secret-key-change-me-in-production-0123456789"
    # Short-lived access token (sent as "Authorization: Bearer ...", kept only in memory)
    access_token_expire_minutes: int = 15
    # Long-lived refresh token (httpOnly cookie, rotated on every use)
    refresh_token_expire_days: int = 7

    # How often the background job adds due recurring expenses. 0 turns the job off.
    recurring_check_hours: float = 6

    model_config = SettingsConfigDict(env_file=".env")

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, url: str) -> str:
        """Hosting providers give 'postgres://' URLs; SQLAlchemy also needs the driver."""
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url


settings = Settings()
