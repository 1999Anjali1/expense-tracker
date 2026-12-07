"""App settings, read from environment variables or a .env file."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Expense Tracker API"
    database_url: str = "sqlite:///./expenses.db"
    cors_origins: list[str] = ["http://localhost:4200"]   # the Angular dev server

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
