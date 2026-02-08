"""Image processing API endpoints: compress, resize, convert."""

import os
import logging
from typing import Optional

from fastapi import APIRouter, File, UploadFile, Form, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse

from app.config import settings
from app.dependencies import save_upload_streaming, cleanup_file
from app.services.image_processor import compress_image, resize_image, convert_image

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Images"])

ALLOWED_FORMATS = {"jpg", "jpeg", "png", "webp", "gif", "bmp", "tiff"}

FORMAT_TO_MIME = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "gif": "image/gif",
    "bmp": "image/bmp",
    "tiff": "image/tiff",
}


def _validate_format(fmt: Optional[str]) -> Optional[str]:
    if fmt is None:
        return None
    fmt = fmt.lower().strip()
    if fmt not in ALLOWED_FORMATS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported format '{fmt}'. Allowed: {', '.join(sorted(ALLOWED_FORMATS))}",
        )
    return fmt


def _get_media_type(fmt: Optional[str]) -> str:
    if fmt is None:
        fmt = "webp"
    return FORMAT_TO_MIME.get(fmt.lower(), "image/webp")


@router.post("/compress")
async def api_compress(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    quality: int = Form(default=80),
    output_format: Optional[str] = Form(default=None),
):
    """Compress an uploaded image."""
    if not 1 <= quality <= 100:
        raise HTTPException(status_code=400, detail="Quality must be between 1 and 100.")

    output_format = _validate_format(output_format)
    input_path = await save_upload_streaming(file)

    try:
        os.makedirs(settings.PROCESSED_DIR, exist_ok=True)
        output_path, metadata = compress_image(
            input_path, settings.PROCESSED_DIR, quality=quality, output_format=output_format
        )
    except Exception as e:
        cleanup_file(input_path)
        logger.error("Compression failed: %s", e)
        raise HTTPException(status_code=422, detail="Image compression failed. The file may be corrupted.")

    # Schedule cleanup of both files after response is sent
    background_tasks.add_task(cleanup_file, input_path)
    background_tasks.add_task(cleanup_file, output_path)

    return FileResponse(
        path=output_path,
        filename=os.path.basename(output_path),
        media_type=_get_media_type(output_format),
        headers={
            "X-Image-Metadata": str(metadata),
            "Cache-Control": "no-store",
        },
    )


@router.post("/resize")
async def api_resize(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    width: Optional[int] = Form(default=None),
    height: Optional[int] = Form(default=None),
    maintain_aspect: bool = Form(default=True),
    output_format: Optional[str] = Form(default=None),
    quality: int = Form(default=90),
):
    """Resize an uploaded image."""
    if width is None and height is None:
        raise HTTPException(status_code=400, detail="At least one of width or height is required.")
    if width is not None and width < 1:
        raise HTTPException(status_code=400, detail="Width must be a positive integer.")
    if height is not None and height < 1:
        raise HTTPException(status_code=400, detail="Height must be a positive integer.")
    if not 1 <= quality <= 100:
        raise HTTPException(status_code=400, detail="Quality must be between 1 and 100.")

    output_format = _validate_format(output_format)
    input_path = await save_upload_streaming(file)

    try:
        os.makedirs(settings.PROCESSED_DIR, exist_ok=True)
        output_path, metadata = resize_image(
            input_path,
            settings.PROCESSED_DIR,
            width=width,
            height=height,
            maintain_aspect=maintain_aspect,
            output_format=output_format,
            quality=quality,
        )
    except Exception as e:
        cleanup_file(input_path)
        logger.error("Resize failed: %s", e)
        raise HTTPException(status_code=422, detail="Image resize failed. The file may be corrupted.")

    background_tasks.add_task(cleanup_file, input_path)
    background_tasks.add_task(cleanup_file, output_path)

    return FileResponse(
        path=output_path,
        filename=os.path.basename(output_path),
        media_type=_get_media_type(output_format),
        headers={
            "X-Image-Metadata": str(metadata),
            "Cache-Control": "no-store",
        },
    )


@router.post("/convert")
async def api_convert(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    target_format: str = Form(...),
    quality: int = Form(default=90),
):
    """Convert an uploaded image to a different format."""
    target_format = _validate_format(target_format)
    if target_format is None:
        raise HTTPException(status_code=400, detail="target_format is required.")
    if not 1 <= quality <= 100:
        raise HTTPException(status_code=400, detail="Quality must be between 1 and 100.")

    input_path = await save_upload_streaming(file)

    try:
        os.makedirs(settings.PROCESSED_DIR, exist_ok=True)
        output_path, metadata = convert_image(
            input_path, settings.PROCESSED_DIR, target_format=target_format, quality=quality
        )
    except Exception as e:
        cleanup_file(input_path)
        logger.error("Conversion failed: %s", e)
        raise HTTPException(status_code=422, detail="Image conversion failed. The file may be corrupted.")

    background_tasks.add_task(cleanup_file, input_path)
    background_tasks.add_task(cleanup_file, output_path)

    return FileResponse(
        path=output_path,
        filename=os.path.basename(output_path),
        media_type=_get_media_type(target_format),
        headers={
            "X-Image-Metadata": str(metadata),
            "Cache-Control": "no-store",
        },
    )
