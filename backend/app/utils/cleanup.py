"""Background task for cleaning up temporary files."""

import asyncio
import logging
import os
import time

from app.config import settings

logger = logging.getLogger(__name__)


async def cleanup_old_files():
    """Periodically remove files older than FILE_TTL_SECONDS from temp dirs."""
    while True:
        await asyncio.sleep(settings.CLEANUP_INTERVAL_SECONDS)
        now = time.time()
        removed = 0
        for directory in [settings.UPLOAD_DIR, settings.PROCESSED_DIR]:
            if not os.path.isdir(directory):
                continue
            try:
                for filename in os.listdir(directory):
                    filepath = os.path.join(directory, filename)
                    if not os.path.isfile(filepath):
                        continue
                    age = now - os.path.getmtime(filepath)
                    if age > settings.FILE_TTL_SECONDS:
                        os.unlink(filepath)
                        removed += 1
            except OSError as e:
                logger.warning("Cleanup error in %s: %s", directory, e)
        if removed:
            logger.info("Cleanup removed %d expired files", removed)
