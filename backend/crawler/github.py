import asyncio
import logging
import os
from urllib.parse import urlparse
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

from backend.parser.markdown_parser import extract_text_from_markdown
from backend.crawler.filter_service import is_relevant_page
from backend.services.embedding_service import process_document

GITHUB_API_BASE = "https://api.github.com"


class GitHubCrawler:
    def __init__(self, token: Optional[str] = None, user_id: int | None = None):
        self.token = token or os.getenv("GITHUB_TOKEN")
        self.user_id = user_id
        self.branch: str | None = None
        self._client: httpx.AsyncClient | None = None
        self.headers = {"Accept": "application/vnd.github.v3+json"}
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(headers=self.headers, timeout=30)
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    def _parse_url(self, url: str) -> tuple[str, str, str | None]:
        path = urlparse(url).path.strip("/")
        parts = path.split("/")

        owner = parts[0]
        repo = parts[1].replace(".git", "") if len(parts) > 1 else ""

        branch = None
        subpath = None
        if len(parts) > 3 and parts[2] in ("tree", "blob"):
            branch = parts[3]
            subpath = "/".join(parts[4:]) if len(parts) > 4 else None

        self.branch = branch
        return owner, repo, subpath

    def _ref_params(self) -> dict:
        return {"ref": self.branch} if self.branch else {}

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

        readme = await self._fetch_readme(owner, repo)
        if readme:
            items.append(readme)
            seen_urls.add(readme["url"])
            events.append({"type": "info", "message": f"Found README: {readme['title']}"})

        doc_files = await self._fetch_directory(owner, repo, path)
        for f in doc_files:
            if f["url"] not in seen_urls:
                items.append(f)
                seen_urls.add(f["url"])
        events.append({"type": "info", "message": f"Found {len(doc_files):,} documentation file(s) in the repository"})

        try:
            wiki_pages = await self._fetch_wiki(owner, repo)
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
        owner, repo, subpath = self._parse_url(url)
        branch_label = f" (branch: {self.branch})" if self.branch else ""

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

    async def _github_get(self, endpoint: str) -> dict | list | None:
        try:
            url = f"{GITHUB_API_BASE}/{endpoint.lstrip('/')}"
            resp = await self.client.get(url, params=self._ref_params())
            if resp.status_code in (404, 403):
                return None
            resp.raise_for_status()
            return resp.json()
        except Exception:
            return None

    async def _github_get_raw(self, url: str) -> str | None:
        try:
            resp = await self.client.get(url)
            if resp.status_code in (404, 403):
                return None
            resp.raise_for_status()
            return resp.text
        except Exception:
            return None

    async def _fetch_readme(self, owner: str, repo: str) -> dict | None:
        data = await self._github_get(f"repos/{owner}/{repo}/readme")
        if not data or not isinstance(data, dict):
            return None
        return await self._process_github_file(owner, repo, data)

    async def _fetch_file(self, owner: str, repo: str, path: str) -> dict | None:
        data = await self._github_get(f"repos/{owner}/{repo}/contents/{path}")
        if not data or not isinstance(data, dict):
            return None
        return await self._process_github_file(owner, repo, data)

    async def _process_github_file(self, owner: str, repo: str, data: dict) -> dict | None:
        name: str = data.get("name", "")
        if not self._is_doc_file(name):
            return None

        download_url = data.get("download_url")
        if not download_url:
            return None

        raw = await self._github_get_raw(download_url)
        if not raw:
            return None

        if self._is_markdown_file(name):
            cleaned = extract_text_from_markdown(raw)
        else:
            cleaned = raw

        branch = self.branch or "main"
        return {
            "url": data.get("html_url", f"https://github.com/{owner}/{repo}/blob/{branch}/{data.get('path', '')}"),
            "title": name,
            "content": raw,
            "cleaned_text": cleaned,
        }

    def _is_markdown_file(self, name: str) -> bool:
        return name.lower().endswith((".md", ".mdx", ".markdown", ".rst"))

    def _is_doc_file(self, name: str) -> bool:
        doc_extensions = (".md", ".mdx", ".rst", ".txt", ".markdown")
        code_extensions = (
            ".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go", ".rs", ".rb",
            ".php", ".c", ".cpp", ".h", ".hpp", ".cs", ".swift", ".kt", ".scala",
            ".sh", ".bash", ".zsh", ".yml", ".yaml", ".json", ".xml", ".toml",
            ".cfg", ".ini", ".conf", ".sql", ".css", ".scss", ".less", ".html",
            ".vue", ".svelte", ".dockerfile", ".makefile",
        )
        skip_patterns = (
            ".github", "node_modules", "__pycache__", ".git",
            ".venv", "venv", ".env", "dist", "build", ".next",
            "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
        )
        ext = f".{name.lower().rsplit('.', 1)[-1]}" if "." in name else f".{name.lower()}"
        return (
            (ext in doc_extensions or ext in code_extensions)
            and not any(p in name for p in skip_patterns)
            and not name.startswith(".")
        )

    async def _fetch_directory(self, owner: str, repo: str, path: str) -> list[dict]:
        try:
            data = await self._github_get(f"repos/{owner}/{repo}/contents/{path}")
        except Exception:
            return []

        if not data or not isinstance(data, list):
            return []

        results = []
        for item in data:
            if not isinstance(item, dict):
                continue
            try:
                if item.get("type") == "file":
                    file_data = await self._process_github_file(owner, repo, item)
                    if file_data:
                        results.append(file_data)
                elif item.get("type") == "dir":
                    nested = await self._fetch_directory(owner, repo, item["path"])
                    results.extend(nested)
            except Exception:
                continue

        return results

    async def _fetch_wiki(self, owner: str, repo: str) -> list[dict]:
        data = await self._github_get(f"repos/{owner}/{repo}/wiki")
        if not data or not isinstance(data, list):
            return []

        results = []
        for item in data:
            if not isinstance(item, dict):
                continue
            name = item.get("name", "")
            if not self._is_doc_file(name):
                continue
            download_url = item.get("download_url")
            if not download_url:
                continue
            raw = await self._github_get_raw(download_url)
            if not raw:
                continue
            cleaned = extract_text_from_markdown(raw)
            results.append({
                "url": item.get("html_url", f"https://github.com/{owner}/{repo}/wiki/{name}"),
                "title": name,
                "content": raw,
                "cleaned_text": cleaned,
            })
        return results
