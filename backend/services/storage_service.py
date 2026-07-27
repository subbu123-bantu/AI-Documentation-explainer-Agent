import os
import logging

import httpx

logger = logging.getLogger(__name__)

FILER_URL = os.getenv("SEAWEEDFS_FILER_URL", "http://seaweedfs_filer:8888")


async def upload_file(filename: str, content: bytes, content_type: str = "application/pdf") -> str:
    filer_path = f"/pdfs/{filename}"
    url = f"{FILER_URL}{filer_path}"

    async with httpx.AsyncClient() as client:
        resp = await client.put(url, content=content, headers={"Content-Type": content_type})
        resp.raise_for_status()

    logger.info("Uploaded %s to SeaweedFS: %s", filename, url)
    return url


async def delete_file(file_url: str):
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.delete(file_url)
            resp.raise_for_status()
            logger.info("Deleted %s from SeaweedFS", file_url)
        except Exception as e:
            logger.warning("Failed to delete %s from SeaweedFS: %s", file_url, e)
