import logging
import os
from urllib.parse import urlparse
from typing import Optional

import httpx

from backend.core.redis import get_cached_github_commit, cache_github_commit
from backend.utils.markdown import extract_text_from_markdown

logger = logging.getLogger(__name__)

GITHUB_API_BASE = "https://api.github.com"

_IGNORE_DIRS = frozenset({
    "node_modules", "__pycache__", ".git", ".venv", "venv", ".env",
    "dist", "build", ".next", ".cache", "target", "bin", "obj",
    "vendor", ".bundle", "eggs", ".eggs", "site-packages",
    ".github", ".vscode", ".idea", "coverage", ".nyc_output",
})

_BINARY_EXTENSIONS = frozenset({
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".svg",
    ".woff", ".woff2", ".ttf", ".eot", ".otf",
    ".zip", ".tar", ".gz", ".bz2", ".7z", ".rar",
    ".exe", ".dll", ".so", ".dylib", ".wasm",
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".mp3", ".mp4", ".avi", ".mov", ".wav", ".flac",
    ".ttf", ".eot", ".woff", ".woff2",
    ".ico", ".icns",
    ".pyc", ".pyo", ".pyd",
    ".o", ".a", ".lib", ".obj",
    ".DS_Store", ".gitkeep",
})


class GitHubAPIClient:
    def __init__(self, token: Optional[str] = None):
        self.token = token or os.getenv("GITHUB_TOKEN")
        self.branch: str | None = None
        self.commit_sha: str | None = None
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

    async def _resolve_commit(self, owner: str, repo: str):
        if self.commit_sha:
            return
        try:
            cached = await get_cached_github_commit(owner, repo, self.branch)
            if cached:
                self.commit_sha = cached
                return
            ref = self.branch or "HEAD"
            data = await self._github_get(f"repos/{owner}/{repo}/commits/{ref}?per_page=1")
            if data and isinstance(data, dict):
                self.commit_sha = data.get("sha", "")
                if self.commit_sha:
                    await cache_github_commit(owner, repo, self.branch, self.commit_sha)
        except Exception:
            logger.warning("Failed to resolve commit SHA for %s/%s", owner, repo)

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
    def _should_skip_path(path: str) -> bool:
        segments = path.replace("\\", "/").split("/")
        return any(seg in _IGNORE_DIRS for seg in segments)

    @staticmethod
    def _is_binary(name: str) -> bool:
        _, ext = os.path.splitext(name.lower())
        return ext in _BINARY_EXTENSIONS or ext == ""

    @staticmethod
    def _is_markdown_file(name: str) -> bool:
        return name.lower().endswith((".md", ".mdx", ".markdown", ".rst"))

    @staticmethod
    def _is_doc_file(name: str, path: str = "") -> bool:
        if GitHubAPIClient._is_binary(name):
            return False

        doc_extensions = (".md", ".mdx", ".rst", ".txt", ".markdown")
        code_extensions = (
            ".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go", ".rs", ".rb",
            ".php", ".c", ".cpp", ".h", ".hpp", ".cs", ".swift", ".kt", ".scala",
            ".sh", ".bash", ".zsh", ".yml", ".yaml", ".json", ".xml", ".toml",
            ".cfg", ".ini", ".conf", ".sql", ".css", ".scss", ".less", ".html",
            ".vue", ".svelte", ".dockerfile", ".makefile",
        )
        ext = f".{name.lower().rsplit('.', 1)[-1]}" if "." in name else ""
        return (
            (ext in doc_extensions or ext in code_extensions)
            and not GitHubAPIClient._should_skip_path(path or name)
            and not name.startswith(".")
        )

    async def _process_github_file(self, owner: str, repo: str, data: dict, path_prefix: str = "") -> dict | None:
        name: str = data.get("name", "")
        file_path: str = data.get("path", name)
        full_path = f"{path_prefix}/{file_path}".strip("/") if path_prefix else file_path

        if not self._is_doc_file(name, full_path):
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
        html_url = data.get(
            "html_url",
            f"https://github.com/{owner}/{repo}/blob/{branch}/{file_path}",
        )

        return {
            "url": html_url,
            "title": name,
            "content": raw,
            "cleaned_text": cleaned,
            "repo": f"{owner}/{repo}",
            "branch": branch,
            "commit": self.commit_sha or "",
            "file_path": file_path,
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

    async def _fetch_directory(self, owner: str, repo: str, path: str, path_prefix: str = "") -> list[dict]:
        try:
            data = await self._github_get(f"repos/{owner}/{repo}/contents/{path}")
        except Exception:
            return []

        if not data or not isinstance(data, list):
            return []

        dirs = []
        files = []
        for item in data:
            if not isinstance(item, dict):
                continue
            item_path = item.get("path", "")
            if self._should_skip_path(item_path):
                continue
            if item.get("type") == "dir":
                dirs.append(item)
            else:
                files.append(item)

        results = []
        for item in files:
            try:
                file_data = await self._process_github_file(owner, repo, item, path_prefix)
                if file_data:
                    results.append(file_data)
            except Exception:
                continue

        for item in dirs:
            try:
                nested = await self._fetch_directory(owner, repo, item["path"], path_prefix)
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
                "repo": f"{owner}/{repo}",
                "branch": self.branch or "main",
                "commit": self.commit_sha or "",
                "file_path": f"wiki/{name}",
            })
        return results


async def crawl_github(url: str, token: str | None = None, user_id: int | None = None, store: str | None = None, version: str | None = None) -> dict:
    from backend.services.crawl_service import GitHubCrawler

    crawler = GitHubCrawler(token=token, user_id=user_id, store=store, version=version)
    results = await crawler.crawl(url)
    return {
        "url": url,
        "files_processed": len(results),
        "results": results,
    }


async def crawl_github_stream(url: str, token: str | None = None, user_id: int | None = None, store: str | None = None, version: str | None = None):
    from backend.services.crawl_service import GitHubCrawler

    crawler = GitHubCrawler(token=token, user_id=user_id, store=store, version=version)
    async for event in crawler.crawl_stream(url):
        yield event
