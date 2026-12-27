from __future__ import annotations

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Dellivery NDR Rescue"
    APP_ENV: str = "development"
    APP_SECRET_KEY: str = "dev-only-secret-change-in-production"
    WEBHOOK_SECRET: str = ""
    DATABASE_URL: str = "sqlite:///./dellivery_ndr.db"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    ENABLE_EVAL_ENDPOINTS: bool = True
    SEED_DEMO_DATA: bool = True

    TMS_BASE_URL: str = "https://d2fx6o52qv8n2b.cloudfront.net"
    TMS_API_KEY: str = ""
    TMS_RATE_LIMIT_PER_MIN: int = 30
    TMS_MAX_RETRIES: int = 5
    TMS_TIMEOUT_SECONDS: float = 20.0

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_INPUT_COST_INR_PER_1M: float = 25.5
    GEMINI_OUTPUT_COST_INR_PER_1M: float = 212.5
    USD_TO_INR: float = 85.0

    DEMO_ADMIN_EMAIL: str = "ops@dellivery.demo"
    DEMO_ADMIN_PASSWORD: str = "ChangeMeOps!2026"
    DEMO_AGENT_EMAIL: str = "desk@dellivery.demo"
    DEMO_AGENT_PASSWORD: str = "ChangeMeDesk!2026"

    LOG_LEVEL: str = "INFO"
    OPS_SUPPORT_CONTACT: str = "ops-help@dellivery.example"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
