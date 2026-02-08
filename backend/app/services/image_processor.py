"""Image processing service using Pillow."""

import logging
import os
from typing import Optional, Tuple

from PIL import Image

from app.config import settings
from app.utils.validation import get_output_extension

logger = logging.getLogger(__name__)

# Pillow format strings
FORMAT_MAP = {
    "jpg": "JPEG",
    "jpeg": "JPEG",
    "png": "PNG",
    "webp": "WEBP",
    "gif": "GIF",
    "bmp": "BMP",
    "tiff": "TIFF",
}


def _open_image(input_path: str) -> Image.Image:
    """Open and validate an image file."""
    img = Image.open(input_path)
    img.load()  # Force full decode to catch corrupt files early
    return img


def _prepare_for_save(img: Image.Image, target_format: str) -> Image.Image:
    """Handle mode conversion needed for certain formats."""
    pil_format = FORMAT_MAP.get(target_format.lower(), "WEBP")

    if pil_format == "JPEG" and img.mode in ("RGBA", "LA", "P"):
        background = Image.new("RGB", img.size, (255, 255, 255))
        if img.mode == "P":
            img = img.convert("RGBA")
        background.paste(img, mask=img.split()[-1] if "A" in img.mode else None)
        return background

    if pil_format in ("BMP",) and img.mode == "RGBA":
        background = Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.split()[3])
        return background

    return img


def compress_image(
    input_path: str,
    output_dir: str,
    quality: int = 85,
    output_format: Optional[str] = None,
) -> Tuple[str, dict]:
    """
    Compress an image with the given quality.
    Returns (output_path, metadata_dict).
    """
    img = _open_image(input_path)
    original_size = os.path.getsize(input_path)

    if output_format is None:
        output_format = "webp"

    pil_format = FORMAT_MAP.get(output_format.lower(), "WEBP")
    ext = get_output_extension(output_format)

    img = _prepare_for_save(img, output_format)

    basename = os.path.splitext(os.path.basename(input_path))[0]
    output_path = os.path.join(output_dir, f"{basename}_compressed{ext}")

    save_kwargs = {"format": pil_format}
    if pil_format in ("JPEG", "WEBP"):
        save_kwargs["quality"] = quality
        save_kwargs["optimize"] = True
    elif pil_format == "PNG":
        save_kwargs["optimize"] = True

    img.save(output_path, **save_kwargs)
    compressed_size = os.path.getsize(output_path)

    return output_path, {
        "original_size": original_size,
        "compressed_size": compressed_size,
        "reduction_percent": round((1 - compressed_size / original_size) * 100, 1) if original_size > 0 else 0,
        "format": output_format.lower(),
        "width": img.width,
        "height": img.height,
    }


def resize_image(
    input_path: str,
    output_dir: str,
    width: Optional[int] = None,
    height: Optional[int] = None,
    maintain_aspect: bool = True,
    output_format: Optional[str] = None,
    quality: int = 90,
) -> Tuple[str, dict]:
    """
    Resize an image to the specified dimensions.
    Returns (output_path, metadata_dict).
    """
    img = _open_image(input_path)
    original_width, original_height = img.size

    if width and width > settings.MAX_IMAGE_DIMENSION:
        width = settings.MAX_IMAGE_DIMENSION
    if height and height > settings.MAX_IMAGE_DIMENSION:
        height = settings.MAX_IMAGE_DIMENSION

    if maintain_aspect:
        if width and height:
            # Fit within the box, preserving aspect ratio
            img.thumbnail((width, height), Image.LANCZOS)
            new_width, new_height = img.size
        elif width:
            ratio = width / original_width
            new_height = round(original_height * ratio)
            new_width = width
            img = img.resize((new_width, new_height), Image.LANCZOS)
        elif height:
            ratio = height / original_height
            new_width = round(original_width * ratio)
            new_height = height
            img = img.resize((new_width, new_height), Image.LANCZOS)
        else:
            new_width, new_height = original_width, original_height
    else:
        new_width = width or original_width
        new_height = height or original_height
        img = img.resize((new_width, new_height), Image.LANCZOS)

    if output_format is None:
        output_format = "webp"

    pil_format = FORMAT_MAP.get(output_format.lower(), "WEBP")
    ext = get_output_extension(output_format)

    img = _prepare_for_save(img, output_format)

    basename = os.path.splitext(os.path.basename(input_path))[0]
    output_path = os.path.join(output_dir, f"{basename}_resized{ext}")

    save_kwargs = {"format": pil_format}
    if pil_format in ("JPEG", "WEBP"):
        save_kwargs["quality"] = quality
        save_kwargs["optimize"] = True
    elif pil_format == "PNG":
        save_kwargs["optimize"] = True

    img.save(output_path, **save_kwargs)

    return output_path, {
        "original_width": original_width,
        "original_height": original_height,
        "new_width": img.width,
        "new_height": img.height,
        "format": output_format.lower(),
        "file_size": os.path.getsize(output_path),
    }


def convert_image(
    input_path: str,
    output_dir: str,
    target_format: str,
    quality: int = 90,
) -> Tuple[str, dict]:
    """
    Convert an image to a different format.
    Returns (output_path, metadata_dict).
    """
    img = _open_image(input_path)
    original_size = os.path.getsize(input_path)

    pil_format = FORMAT_MAP.get(target_format.lower())
    if pil_format is None:
        raise ValueError(f"Unsupported target format: {target_format}")

    ext = get_output_extension(target_format)
    img = _prepare_for_save(img, target_format)

    basename = os.path.splitext(os.path.basename(input_path))[0]
    output_path = os.path.join(output_dir, f"{basename}_converted{ext}")

    save_kwargs = {"format": pil_format}
    if pil_format in ("JPEG", "WEBP"):
        save_kwargs["quality"] = quality
        save_kwargs["optimize"] = True
    elif pil_format == "PNG":
        save_kwargs["optimize"] = True

    img.save(output_path, **save_kwargs)
    converted_size = os.path.getsize(output_path)

    return output_path, {
        "original_size": original_size,
        "converted_size": converted_size,
        "target_format": target_format.lower(),
        "width": img.width,
        "height": img.height,
    }
