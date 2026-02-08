"""Shared dependencies for route handlers: streaming upload, validation."""

import os
import logging
from typing import Optional

from fastapi import UploadFile, HTTPException

from app.config import settings
from app.utils.validation import validate_image_content, sanitize_filename

logger = logging.getLogger(__name__)

CHUNK_SIZE = 64 * 1024  # 64 KB chunks for streaming


async def save_upload_streaming(file: UploadFile) -> str:
    """
    Stream an uploaded file to disk with size and type validation.
    Returns the path to the saved file.
    Raises HTTPException on validation failure.
    """
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    # Read first chunk for magic byte validation
    first_chunk = await file.read(CHUNK_SIZE)
    if not first_chunk:
        raise HTTPException(status_code=400, detail="Empty file uploaded.")

    is_valid, result = validate_image_content(first_chunk, file.content_type)
    if not is_valid:
        raise HTTPException(status_code=422, detail=result)

    safe_name = sanitize_filename(file.filename or "upload.bin")
    dest_path = os.path.join(settings.UPLOAD_DIR, safe_name)

    # Ensure we don't write outside UPLOAD_DIR (path traversal guard)
    real_dest = os.path.realpath(dest_path)
    real_upload_dir = os.path.realpath(settings.UPLOAD_DIR)
    if not real_dest.startswith(real_upload_dir + os.sep):
        raise HTTPException(status_code=400, detail="Invalid filename.")

    total_size = len(first_chunk)

    try:
        with open(dest_path, "wb") as f:
            f.write(first_chunk)
            while True:
                chunk = await file.read(CHUNK_SIZE)
                if not chunk:
                    break
                total_size += len(chunk)
                if total_size > settings.max_file_size_bytes:
                    # Clean up partial file
                    f.close()
                    os.unlink(dest_path)
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds maximum size of {settings.MAX_FILE_SIZE_MB} MB.",
                    )
                f.write(chunk)
    except HTTPException:
        raise
    except OSError as e:
        logger.error("File write error: %s", e)
        raise HTTPException(status_code=500, detail="Failed to save uploaded file.")

    return dest_path


def cleanup_file(path: Optional[str]):
    """Remove a file if it exists. Used for cleaning up after processing."""
    if path and os.path.isfile(path):
        try:
            os.unlink(path)
        except OSError:
            pass
