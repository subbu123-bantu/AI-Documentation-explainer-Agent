import logging
import os
from urllib.parse import urlparse
from typing import Optional

import httpx

from backend.utils.markdown import extract_text_from_markdown

logger = logging.getLogger(__name__)

GITHUB_API_BASE = "https://api.github.com"


class GitHubAPIClient:
    def __init__(self, token: Optional[str] = None):
        self.token = token or os.getenv("GITHUB_TOKEN")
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

    @staticmethod
    def _is_markdown_file(name: str) -> bool:
        return name.lower().endswith((".md", ".mdx", ".markdown", ".rst"))

    @staticmethod
    def _is_doc_file(name: str) -> bool:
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


async def crawl_github(url: str, token: str | None = None, user_id: int | None = None) -> dict:
    from backend.services.crawl_service import GitHubCrawler

    crawler = GitHubCrawler(token=token, user_id=user_id)
    results = await crawler.crawl(url)
    return {
        "url": url,
        "files_processed": len(results),
        "results": results,
    }


async def crawl_github_stream(url: str, token: str | None = None, user_id: int | None = None):
    from backend.services.crawl_service import GitHubCrawler

    crawler = GitHubCrawler(token=token, user_id=user_id)
    async for event in crawler.crawl_stream(url):
        yield event
