"""
AI-OS Doctor - Backend Configuration Management
Loads runtime settings from environment variables and .env file via Pydantic Settings.
"""

import os
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Encapsulates backend service settings with type validation."""

    # Application Metadata
    APP_NAME: str = "AI-OS-Doctor"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Server Bind Configuration
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Security & Tokens
    SECRET_KEY: str = "supersecret-dev-jwt-key-change-in-production-min-32-chars-long"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    AGENT_INGESTION_KEY: str = "dev-agent-key-secret-9876543210"

    # Persistence
    DATABASE_URL: str = "sqlite:///./ai_os_doctor.db"

    # CORS Whitelist (comma-delimited)
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent.parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins(self) -> List[str]:
        """Parses comma-separated origins into a list of strings."""
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]


settings = Settings()

