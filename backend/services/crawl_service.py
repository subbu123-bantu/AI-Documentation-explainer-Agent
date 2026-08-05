import asyncio
import io
import logging
from typing import Optional

import httpx
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig
from crawl4ai.deep_crawling import BFSDeepCrawlStrategy
from pypdf import PdfReader

from backend.services.embedding_service import process_crawl_result, process_document
from backend.services.crawler_service import discover_pages_from_llms, MAX_PAGES
from backend.utils.filter import is_relevant_page
from backend.services.storage_service import upload_file
from backend.services.github_service import GitHubAPIClient

logger = logging.getLogger(__name__)


# ─── GitHub Crawler ───

class GitHubCrawler:
    def __init__(self, token=None, user_id=None, store=None, version=None):
        self.api = GitHubAPIClient(token=token)
        self.user_id = user_id
        self.store = store
        self.version = version

    @property
    def branch(self):
        return self.api.branch

    async def close(self):
        await self.api.close()

    async def crawl(self, url: str) -> list[dict]:
        results: list[dict] = []
        try:
            async for event in self.crawl_stream(url):
                if event["type"] == "processed":
                    results.append(event)
        finally:
            await self.close()
        return results

    async def _discover_items(self, owner: str, repo: str, subpath: str | None = None) -> tuple[list[dict], list[dict]]:
        items: list[dict] = []
        seen_urls: set[str] = set()
        events: list[dict] = []
        path = subpath or ""

        readme = await self.api._fetch_readme(owner, repo)
        if readme:
            items.append(readme)
            seen_urls.add(readme["url"])
            events.append({"type": "info", "message": f"Found README: {readme['title']}"})

        doc_files = await self.api._fetch_directory(owner, repo, path)
        for f in doc_files:
            if f["url"] not in seen_urls:
                items.append(f)
                seen_urls.add(f["url"])
        events.append({"type": "info", "message": f"Found {len(doc_files):,} documentation file(s) in the repository"})

        try:
            wiki_pages = await self.api._fetch_wiki(owner, repo)
            for w in wiki_pages:
                if w["url"] not in seen_urls:
                    items.append(w)
                    seen_urls.add(w["url"])
            if wiki_pages:
                events.append({"type": "info", "message": f"Found {len(wiki_pages)} wiki page(s)"})
        except Exception as e:
            logger.warning("Wiki fetch failed: %s", e)

        docs_items = [it for it in items if it.get("file_path", "").startswith("docs/")]
        other_items = [it for it in items if not it.get("file_path", "").startswith("docs/")]
        items = docs_items + other_items

        return items, events

    async def _process_item(self, item: dict, i: int, total: int):
        yield {"type": "fetching", "url": item["url"], "index": i, "total": total}

        if not await is_relevant_page(item["url"], item["title"], item.get("cleaned_text") or item.get("content", "")):
            yield {"type": "filtered", "url": item["url"], "title": item["title"], "index": i, "total": total}
            return

        try:
            result = await asyncio.get_running_loop().run_in_executor(
                None, process_document,
                item["url"], item["title"], item["content"],
                item.get("cleaned_text") or "", self.user_id,
                item.get("repo", ""), item.get("branch", ""),
                item.get("commit", ""), item.get("file_path", ""),
                self.store, self.version,
            )
            item["_processed"] = result
            yield {
                "type": "processed",
                "url": item["url"],
                "title": item["title"],
                "document_id": result.get("document_id"),
                "chunks": result.get("chunks"),
                "index": i,
                "total": total,
                "repo": item.get("repo", ""),
                "branch": item.get("branch", ""),
                "commit": item.get("commit", ""),
                "file_path": item.get("file_path", ""),
            }
        except Exception as e:
            item["_error"] = str(e)
            yield {"type": "error", "url": item["url"], "error": str(e), "index": i, "total": total}

    async def crawl_stream(self, url: str):
        owner, repo, subpath = self.api._parse_url(url)
        branch_label = f" (branch: {self.api.branch})" if self.api.branch else ""

        yield {"type": "discovering", "message": f"Discovering files in {owner}/{repo}{branch_label}..."}

        await self.api._resolve_commit(owner, repo)
        if self.api.commit_sha:
            yield {"type": "info", "message": f"Commit: {self.api.commit_sha[:7]}"}

        items, discovery_events = await self._discover_items(owner, repo, subpath)
        for event in discovery_events:
            yield event

        total = len(items)
        yield {"type": "discovered", "count": total, "message": f"Found {total} file(s) total"}

        if total == 0:
            yield {"type": "done", "results": [], "message": "No documentation files found"}
            return

        processed = []
        for i, item in enumerate(items):
            async for event in self._process_item(item, i, total):
                if event.get("type") == "processed":
                    processed.append(item)
                yield event

        yield {"type": "done", "results": processed, "message": f"Processed {len(processed)} file(s)"}


# ─── Web Crawl ───

async def crawl(url: str, user_id: int) -> list[dict]:
    results: list[dict] = []
    async for _ in _crawl_stream(url, results, user_id):
        ...
    return results


async def _process_single_result(result, user_id: int, completed: int, total, results: list[dict], store=None, version=None):
    if not result.success:
        yield {"type": "error", "url": result.url, "error": result.error_message, "index": completed, "total": total}
        return

    title = result.metadata.get("title", "") if result.metadata else ""
    markdown = result.markdown or "" if hasattr(result, "markdown") else ""

    yield {"type": "fetching", "url": result.url, "index": completed, "total": total}

    if not await is_relevant_page(result.url, title, markdown):
        yield {"type": "filtered", "url": result.url, "title": title, "index": completed, "total": total}
        return

    processed = await process_crawl_result(
        url=result.url,
        title=title,
        markdown=markdown,
        user_id=user_id,
        store=store,
        version=version,
    )
    entry = {"url": result.url, "title": title, "_processed": processed}
    results.append(entry)
    yield {"type": "processed", "url": result.url, "title": title, "document_id": processed.get("document_id"), "chunks": processed.get("chunks"), "index": completed, "total": total}


async def _crawl_llms(url: str, results: list[dict], user_id: int, store=None, version=None):
    llms_pages = await discover_pages_from_llms(url)
    pages_list = list(llms_pages)[:MAX_PAGES]
    total = len(pages_list)

    yield {"type": "discovered", "count": total, "message": f"Found {total} page(s) from llms.txt"}
    yield {"type": "info", "message": f"Crawling with crawl4ai ({total} pages)..."}

    run_config = CrawlerRunConfig(stream=True, verbose=False, word_count_threshold=0)

    try:
        async with AsyncWebCrawler() as crawler:
            completed = 0
            async for result in await crawler.arun_many(pages_list, config=run_config):
                completed += 1
                async for event in _process_single_result(result, user_id, completed, total, results, store=store, version=version):
                    yield event
    except asyncio.CancelledError:
        raise
    except Exception as e:
        logger.exception("crawl4ai llms crawl failed for %s: %s", url, e)
        yield {"type": "error", "url": url, "error": str(e)}


async def _crawl_deep(url: str, results: list[dict], user_id: int, store=None, version=None):
    yield {"type": "discovering", "message": "No llms.txt found, using crawl4ai deep crawl..."}

    strategy = BFSDeepCrawlStrategy(
        max_depth=5,
        include_external=False,
        max_pages=MAX_PAGES,
    )
    config = CrawlerRunConfig(
        deep_crawl_strategy=strategy,
        stream=True,
        verbose=False,
        word_count_threshold=0,
    )

    try:
        async with AsyncWebCrawler() as crawler:
            completed = 0
            async for result in await crawler.arun(url, config=config):
                completed += 1
                total = "?"
                async for event in _process_single_result(result, user_id, completed, total, results, store=store, version=version):
                    yield event
    except asyncio.CancelledError:
        raise
    except Exception as e:
        logger.exception("crawl4ai deep crawl failed for %s: %s", url, e)
        yield {"type": "error", "url": url, "error": str(e)}


async def _crawl_stream(url: str, results: list[dict] | None = None, user_id: int | None = None, store=None, version=None):
    if results is None:
        results = []

    yield {"type": "discovering", "message": f"Starting crawl of {url}..."}

    llms_pages = await discover_pages_from_llms(url)

    if user_id is None:
        yield {"type": "error", "message": "User ID is required"}
        return

    if llms_pages:
        async for event in _crawl_llms(url, results, user_id, store=store, version=version):
            yield event
    else:
        async for event in _crawl_deep(url, results, user_id, store=store, version=version):
            yield event

    yield {"type": "done", "results": results, "message": f"Crawled {len(results)} page(s)"}


# ─── PDF Crawl ───

async def download_and_extract_pdf(url: str) -> str:
    async with httpx.AsyncClient(follow_redirects=True, timeout=60) as client:
        resp = await client.get(url)
        resp.raise_for_status()

    return _extract_text_from_bytes(resp.content)


def _extract_text_from_bytes(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text)
    return "\n\n".join(pages)


async def crawl_pdf(url: str, user_id: int, store=None, version=None) -> dict:
    text = await download_and_extract_pdf(url)

    title = url.rstrip("/").split("/")[-1]
    if not title.endswith(".pdf"):
        title += ".pdf"

    result = process_document(
        url=url,
        title=title,
        raw_html="",
        cleaned_text=text,
        user_id=user_id,
        store=store,
        version=version,
    )

    return {"url": url, "title": title, "_processed": result}


async def crawl_pdf_bytes(filename: str, data: bytes, user_id: int, store=None, version=None) -> dict:
    text = _extract_text_from_bytes(data)

    filer_url = await upload_file(filename, data)

    title = filename

    result = process_document(
        url=filer_url,
        title=title,
        raw_html="",
        cleaned_text=text,
        user_id=user_id,
        store=store,
        version=version,
    )

    return {"url": filer_url, "title": title, "_processed": result}


async def pdf_stream(url: str, user_id: int, store=None, version=None):
    try:
        yield {"type": "discovering", "message": "Downloading PDF: " + url}
        result = await crawl_pdf(url, user_id, store=store, version=version)
        processed = result["_processed"]
        yield {
            "type": "processed",
            "url": result["url"],
            "title": result["title"],
            "document_id": processed.get("document_id"),
            "chunks": processed.get("chunks"),
            "index": 1,
            "total": 1,
        }
        yield {"type": "done", "results": [result], "message": "PDF indexed: " + result["title"]}
    except Exception as e:
        yield {"type": "error", "url": url, "error": str(e)}
        yield {"type": "done", "results": [], "message": "PDF crawl failed"}
