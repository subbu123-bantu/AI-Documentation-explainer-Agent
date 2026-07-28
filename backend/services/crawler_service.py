import logging
import re
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

LLMS_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
MAX_PAGES = 300
REQUEST_TIMEOUT = 30


async def discover_pages_from_llms(url: str) -> set[str]:
    base = url.rstrip("/")
    hostname = urlparse(url).hostname
    pages: set[str] = set()

    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True) as client:
        llms_url = f"{base}/llms.txt"
        try:
            resp = await client.get(llms_url)
            if resp.status_code == 200 and resp.text.strip():
                for match in LLMS_LINK.finditer(resp.text):
                    page_url = match.group(2)
                    if page_url.startswith("/"):
                        page_url = base + page_url
                    parsed = urlparse(page_url)
                    if not parsed.hostname or parsed.hostname == hostname:
                        pages.add(page_url)
        except Exception as e:
            logger.warning("Failed to fetch llms.txt from %s: %s", llms_url, e)
    return pages
