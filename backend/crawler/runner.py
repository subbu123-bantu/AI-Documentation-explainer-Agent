import asyncio
import logging
import re
from urllib.parse import urlparse, urljoin

import httpx
from bs4 import BeautifulSoup

from backend.crawler.pipeline import process_crawl_result

logger = logging.getLogger(__name__)

LLMS_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
SKIP_EXTENSIONS = re.compile(
    r"\.(png|jpg|jpeg|gif|svg|webp|ico|css|js|json|xml|zip|tar|gz|pdf|mp4|mp3|woff2?|eot|ttf)(\?|#)?$",
    re.I,
)

MAX_PAGES = 300
CONCURRENCY = 10
REQUEST_TIMEOUT = 30


async def crawl(url: str, use_playwright: bool = False) -> list[dict]:
    base = url.rstrip("/")
    hostname = urlparse(url).hostname
    pages_to_crawl: set[str] = set()
    results: list[dict] = []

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
                        pages_to_crawl.add(page_url)
                logger.info("Discovered %d pages from llms.txt", len(pages_to_crawl))
        except Exception as e:
            logger.warning("Failed to fetch llms.txt: %s", e)

        if not pages_to_crawl:
            logger.info("No pages from llms.txt, falling back to link crawl")
            pages_to_crawl = await _discover_links(client, url, hostname)

        if not pages_to_crawl:
            return results

        sem = asyncio.Semaphore(CONCURRENCY)

        async def fetch_and_process(page_url: str):
            async with sem:
                try:
                    resp = await client.get(page_url)
                    if resp.status_code != 200:
                        return
                    content_type = resp.headers.get("content-type", "")
                    page_text = resp.text

                    title = ""
                    if "text/html" in content_type:
                        soup = BeautifulSoup(page_text, "lxml")
                        title_tag = soup.find("title")
                        if title_tag:
                            title = title_tag.get_text(strip=True)
                    else:
                        title_line = page_text.split("\n")[0]
                        if title_line.startswith("# "):
                            title = title_line.lstrip("# ").strip()
                        if not title:
                            title = page_url.rsplit("/", 1)[-1].rsplit(".", 1)[0]

                    result = await process_crawl_result(
                        url=page_url,
                        title=title,
                        raw_html=page_text,
                        content_type=content_type,
                    )
                    results.append({
                        "url": page_url,
                        "title": title,
                        "_processed": result,
                    })
                except Exception as e:
                    logger.warning("Failed to fetch %s: %s", page_url, e)

        tasks = [fetch_and_process(p) for p in list(pages_to_crawl)[:MAX_PAGES]]
        await asyncio.gather(*tasks)

    return results


async def _discover_links(client: httpx.AsyncClient, url: str, hostname: str) -> set[str]:
    try:
        resp = await client.get(url)
        if resp.status_code != 200:
            return set()

        soup = BeautifulSoup(resp.text, "lxml")
        found: set[str] = set()
        base = url.rstrip("/")

        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"].strip()
            absolute = urljoin(url, href)
            parsed = urlparse(absolute)
            if (
                parsed.hostname == hostname
                and not parsed.fragment
                and parsed.scheme.startswith("http")
            ):
                path = parsed.path.rstrip("/")
                if path and path != "/" and not SKIP_EXTENSIONS.search(path):
                    found.add(absolute)

        return found
    except Exception as e:
        logger.warning("Link discovery failed: %s", e)
        return set()
