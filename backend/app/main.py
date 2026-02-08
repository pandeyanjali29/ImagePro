"""FastAPI application entry point."""

import asyncio
import logging
import json
import os
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.config import settings
from app.middleware.rate_limiter import RateLimitMiddleware
from app.middleware.error_handler import ErrorHandlerMiddleware
from app.routers import health, images
from app.utils.cleanup import cleanup_old_files


# --- Logging setup ---
def _setup_logging():
    """Configure logging based on environment."""
    level = logging.DEBUG if settings.DEBUG else logging.INFO

    if settings.ENV == "production":
        # JSON structured logging for production (easy to parse by log aggregators)
        class JsonFormatter(logging.Formatter):
            def format(self, record):
                return json.dumps({
                    "timestamp": self.formatTime(record),
                    "level": record.levelname,
                    "logger": record.name,
                    "message": record.getMessage(),
                })

        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logging.basicConfig(level=level, handlers=[handler])
    else:
        # Human-readable logging for local development
        logging.basicConfig(
            level=level,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )


_setup_logging()
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
)

# --- Middleware (order matters: outermost first) ---

# Gzip/Brotli compression
app.add_middleware(GZipMiddleware, minimum_size=500)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Image-Metadata", "X-RateLimit-Limit", "X-RateLimit-Remaining"],
)

# Rate limiting
app.add_middleware(RateLimitMiddleware)

# Centralized error handling
app.add_middleware(ErrorHandlerMiddleware)

# --- Routers ---
app.include_router(health.router)
app.include_router(images.router)


@app.on_event("startup")
async def startup_event():
    """Create temp directories and start background cleanup task."""
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    os.makedirs(settings.PROCESSED_DIR, exist_ok=True)
    logger.info(
        "%s v%s starting (env=%s). Max upload: %d MB",
        settings.APP_NAME,
        settings.APP_VERSION,
        settings.ENV,
        settings.MAX_FILE_SIZE_MB,
    )
    asyncio.create_task(cleanup_old_files())


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down %s", settings.APP_NAME)
