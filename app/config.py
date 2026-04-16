"""
Configuration management for Trade Opportunities API.

Loads settings from environment variables with sensible defaults.
Uses pydantic-settings for type-safe configuration.
"""

import os
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # ── Application ──────────────────────────────────────────────────
    APP_NAME: str = "Trade Opportunities API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # ── API Keys ─────────────────────────────────────────────────────
    GEMINI_API_KEY: str = ""
    SERPAPI_KEY: str = ""

    # ── Security ─────────────────────────────────────────────────────
    SECRET_KEY: str = "change-me-in-production-please"
    API_KEY_LENGTH: int = 32
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRY_MINUTES: int = 60

    # ── Rate Limiting ────────────────────────────────────────────────
    RATE_LIMIT_PER_MINUTE: int = 10
    RATE_LIMIT_PER_HOUR: int = 100

    # ── Session ──────────────────────────────────────────────────────
    SESSION_EXPIRY_MINUTES: int = 30

    # ── AI / Gemini ──────────────────────────────────────────────────
    GEMINI_MODEL: str = "gemini-1.5-flash"
    MAX_TOKENS: int = 4096
    TEMPERATURE: float = 0.7

    # ── Timeouts (seconds) ───────────────────────────────────────────
    REQUEST_TIMEOUT: int = 30
    AI_API_TIMEOUT: int = 20
    SCRAPING_TIMEOUT: int = 10

    # ── Cache TTLs (seconds) ─────────────────────────────────────────
    AI_CACHE_TTL: int = 3600        # 1 hour
    SEARCH_CACHE_TTL: int = 1800    # 30 minutes

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return Settings()
