"""File validation utilities: MIME type checking, magic bytes, safe filenames."""

import os
import re
import uuid
from typing import Optional, Tuple

# Magic byte signatures for supported image formats
MAGIC_BYTES = {
    "image/jpeg": [
        (b"\xff\xd8\xff\xe0", 0),
        (b"\xff\xd8\xff\xe1", 0),
        (b"\xff\xd8\xff\xe2", 0),
        (b"\xff\xd8\xff\xee", 0),
        (b"\xff\xd8\xff\xdb", 0),
        (b"\xff\xd8\xff\xed", 0),
    ],
    "image/png": [
        (b"\x89PNG\r\n\x1a\n", 0),
    ],
    "image/webp": [
        (b"RIFF", 0),  # RIFF header; also check for WEBP at offset 8
    ],
    "image/gif": [
        (b"GIF87a", 0),
        (b"GIF89a", 0),
    ],
    "image/bmp": [
        (b"BM", 0),
    ],
    "image/tiff": [
        (b"II\x2a\x00", 0),
        (b"MM\x00\x2a", 0),
    ],
}

ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif",
    "image/bmp",
    "image/tiff",
}

EXTENSION_TO_MIME = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".tiff": "image/tiff",
    ".tif": "image/tiff",
}


def detect_mime_from_magic_bytes(header: bytes) -> Optional[str]:
    """Detect MIME type from file header magic bytes."""
    for mime_type, signatures in MAGIC_BYTES.items():
        for signature, offset in signatures:
            if header[offset : offset + len(signature)] == signature:
                # Extra check for WebP: bytes 8-12 must be "WEBP"
                if mime_type == "image/webp":
                    if len(header) >= 12 and header[8:12] == b"WEBP":
                        return mime_type
                    continue
                return mime_type
    return None


def validate_image_content(header: bytes, declared_content_type: Optional[str]) -> Tuple[bool, str]:
    """
    Validate image by checking magic bytes against declared content type.
    Returns (is_valid, detected_mime_or_error_message).
    """
    if len(header) < 12:
        return False, "File too small to be a valid image"

    detected_mime = detect_mime_from_magic_bytes(header)

    if detected_mime is None:
        return False, "File content does not match any supported image format"

    if detected_mime not in ALLOWED_MIME_TYPES:
        return False, f"Detected format '{detected_mime}' is not supported"

    if declared_content_type and declared_content_type not in ALLOWED_MIME_TYPES:
        return False, f"Declared content type '{declared_content_type}' is not allowed"

    if declared_content_type and declared_content_type != detected_mime:
        # Allow jpeg variants
        jpeg_types = {"image/jpeg", "image/jpg"}
        if not ({declared_content_type, detected_mime} <= jpeg_types):
            return False, (
                f"Content type mismatch: declared '{declared_content_type}' "
                f"but detected '{detected_mime}'"
            )

    return True, detected_mime


def sanitize_filename(filename: str) -> str:
    """
    Create a safe filename: strip path components, remove dangerous chars,
    and prepend a UUID to prevent collisions and enumeration.
    """
    # Strip any directory components (path traversal protection)
    filename = os.path.basename(filename)

    # Remove null bytes
    filename = filename.replace("\x00", "")

    # Keep only safe characters
    name, ext = os.path.splitext(filename)
    name = re.sub(r"[^a-zA-Z0-9_\-]", "_", name)
    ext = re.sub(r"[^a-zA-Z0-9.]", "", ext).lower()

    # Truncate long names
    name = name[:50]

    if not ext:
        ext = ".bin"

    unique_id = uuid.uuid4().hex[:12]
    return f"{unique_id}_{name}{ext}"


def get_output_extension(target_format: str) -> str:
    """Get file extension for target format."""
    mapping = {
        "jpeg": ".jpg",
        "jpg": ".jpg",
        "png": ".png",
        "webp": ".webp",
        "gif": ".gif",
        "bmp": ".bmp",
        "tiff": ".tiff",
    }
    return mapping.get(target_format.lower(), ".webp")
