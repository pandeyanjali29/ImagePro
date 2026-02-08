"""Application configuration loaded from environment variables."""

import os
from pathlib import Path
from pydantic_settings import BaseSettings
from typing import List


def _get_env_file() -> str:
    """Determine which .env file to load based on ENV variable."""
    env = os.getenv("ENV", "local")
    env_file = Path(__file__).resolve().parent.parent / f".env.{env}"
    if env_file.exists():
        return str(env_file)
    # Fallback to .env.local
    fallback = Path(__file__).resolve().parent.parent / ".env.local"
    return str(fallback) if fallback.exists() else ""


class Settings(BaseSettings):
    ENV: str = "local"
    APP_NAME: str = "ImagePro API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # CORS
    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000"]

    # File handling
    MAX_FILE_SIZE_MB: int = 20
    UPLOAD_DIR: str = "/tmp/imagepro_uploads"
    PROCESSED_DIR: str = "/tmp/imagepro_processed"
    CLEANUP_INTERVAL_SECONDS: int = 300
    FILE_TTL_SECONDS: int = 600

    # Rate limiting
    RATE_LIMIT_REQUESTS: int = 30
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    # Image processing defaults
    DEFAULT_JPEG_QUALITY: int = 85
    DEFAULT_WEBP_QUALITY: int = 80
    MAX_IMAGE_DIMENSION: int = 8000

    # Workers (used by gunicorn in production)
    WORKERS: int = 4

    @property
    def max_file_size_bytes(self) -> int:
        return self.MAX_FILE_SIZE_MB * 1024 * 1024

    class Config:
        env_file = _get_env_file()
        env_file_encoding = "utf-8"


settings = Settings()
