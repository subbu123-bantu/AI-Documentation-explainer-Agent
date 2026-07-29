import os
import logging
import re
from urllib.parse import urljoin

import httpx

logger = logging.getLogger(__name__)

FILER_URL = os.getenv("SEAWEEDFS_FILER_URL", "https://seaweedfs_filer:8888")
_SAFE_FILENAME_RE = re.compile(r"^[a-zA-Z0-9_.-]+$")


def _validate_filename(filename: str) -> str:
    sanitized = os.path.basename(filename)
    if not _SAFE_FILENAME_RE.match(sanitized):
        raise ValueError(f"Unsafe filename: {sanitized}")
    return sanitized


async def upload_file(filename: str, content: bytes, content_type: str = "application/pdf") -> str:
    safe_name = _validate_filename(filename)
    filer_path = f"/pdfs/{safe_name}"
    url = urljoin(FILER_URL, filer_path)

    async with httpx.AsyncClient() as client:
        resp = await client.put(url, content=content, headers={"Content-Type": content_type})
        resp.raise_for_status()

    logger.info("Uploaded file to SeaweedFS: %s", safe_name)
    return url


async def delete_file(file_url: str):
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.delete(file_url)
            resp.raise_for_status()
        except Exception as e:
            logger.warning("Failed to delete file from SeaweedFS: %s", e)
