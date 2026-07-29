import asyncio
import logging

from backend.crawler.filter_service import is_relevant_page
from backend.services.embedding_service import process_document
from backend.services.github_service import GitHubAPIClient

logger = logging.getLogger(__name__)


class GitHubCrawler:
    def __init__(self, token=None, user_id=None):
        self.api = GitHubAPIClient(token=token)
        self.user_id = user_id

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
            }
        except Exception as e:
            item["_error"] = str(e)
            yield {"type": "error", "url": item["url"], "error": str(e), "index": i, "total": total}

    async def crawl_stream(self, url: str):
        owner, repo, subpath = self.api._parse_url(url)
        branch_label = f" (branch: {self.api.branch})" if self.api.branch else ""

        yield {"type": "discovering", "message": f"Discovering files in {owner}/{repo}{branch_label}..."}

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
