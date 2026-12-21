"""Application configuration.

All settings are read from environment variables with sane defaults so the
demo runs out of the box. In a real service these would be injected by the
deployment platform (Docker / K8s config map).
"""
from __future__ import annotations

import os
from functools import lru_cache


class Settings:
    def __init__(self) -> None:
        self.app_name: str = os.getenv("APP_NAME", "KYB Data API")
        self.environment: str = os.getenv("ENVIRONMENT", "local")
        self.database_url: str = os.getenv(
            "DATABASE_URL", "sqlite:///./kyb_demo.db"
        )
        # Comma separated list of API keys accepted by the demo.
        self.api_keys: set[str] = {
            key.strip()
            for key in os.getenv("API_KEYS", "demo-key,agent-key").split(",")
            if key.strip()
        }
        self.rate_limit_per_minute: int = int(
            os.getenv("RATE_LIMIT_PER_MINUTE", "120")
        )

    @property
    def is_local(self) -> bool:
        return self.environment == "local"


@lru_cache
def get_settings() -> Settings:
    return Settings()
