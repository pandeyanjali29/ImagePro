"""Centralized exception handling."""

import logging
import traceback

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from PIL import UnidentifiedImageError

logger = logging.getLogger(__name__)


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """Catch unhandled exceptions and return proper JSON error responses."""

    async def dispatch(self, request: Request, call_next):
        try:
            response = await call_next(request)
            return response
        except UnidentifiedImageError:
            logger.warning("Corrupt or unreadable image uploaded")
            return JSONResponse(
                status_code=422,
                content={"detail": "The uploaded file is not a valid image or is corrupted."},
            )
        except ValueError as e:
            logger.warning("Value error: %s", e)
            return JSONResponse(
                status_code=400,
                content={"detail": str(e)},
            )
        except Exception:
            logger.error("Unhandled exception:\n%s", traceback.format_exc())
            return JSONResponse(
                status_code=500,
                content={"detail": "An internal server error occurred."},
            )
