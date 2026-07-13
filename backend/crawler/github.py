import os
from urllib.parse import urlparse
from typing import Optional

import httpx

from backend.parser.markdown_parser import extract_text_from_markdown

GITHUB_API_BASE = "https://api.github.com"


class GitHubCrawler:
    def __init__(self, token: Optional[str] = None):
        self.token = token or os.getenv("GITHUB_TOKEN")
        self.headers = {"Accept": "application/vnd.github.v3+json"}
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"

    def _parse_url(self, url: str) -> tuple[str, str, str | None]:
        path = urlparse(url).path.strip("/")
        parts = path.split("/")

        owner = parts[0]
        repo = parts[1].replace(".git", "") if len(parts) > 1 else ""

        subpath = None
        if len(parts) > 3 and parts[2] in ("tree", "blob"):
            subpath = "/".join(parts[4:])

        return owner, repo, subpath

    async def crawl(self, url: str) -> list[dict]:
        owner, repo, subpath = self._parse_url(url)
        results: list[dict] = []

        readme = await self._fetch_readme(owner, repo)
        if readme:
            results.append(readme)

        search_path = subpath or "docs"
        doc_files = await self._fetch_directory(owner, repo, search_path)
        results.extend(doc_files)

        try:
            wiki_pages = await self._fetch_wiki(owner, repo)
            results.extend(wiki_pages)
        except Exception:
            pass

        from backend.services.embedding_service import process_document

        processed = []
        for item in results:
            try:
                result = process_document(
                    url=item["url"],
                    title=item["title"],
                    raw_html=item["content"],
                    cleaned_text=item.get("cleaned_text"),
                )
                item["_processed"] = result
            except Exception as e:
                item["_error"] = str(e)
            processed.append(item)

        return processed

    async def _github_get(self, endpoint: str) -> dict | list | None:
        url = f"{GITHUB_API_BASE}/{endpoint.lstrip('/')}"
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=self.headers, timeout=30)
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.json()

    async def _github_get_raw(self, url: str) -> str | None:
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=self.headers, timeout=30)
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.text

    async def _fetch_readme(self, owner: str, repo: str) -> dict | None:
        data = await self._github_get(f"repos/{owner}/{repo}/readme")
        if not data or not isinstance(data, dict):
            return None
        return await self._process_github_file(owner, repo, data)

    async def _fetch_file(self, owner: str, repo: str, path: str, branch: str = "main") -> dict | None:
        data = await self._github_get(f"repos/{owner}/{repo}/contents/{path}")
        if not data or not isinstance(data, dict):
            data = await self._github_get(f"repos/{owner}/{repo}/contents/{path}?ref={branch}")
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

        cleaned = extract_text_from_markdown(raw)

        return {
            "url": data.get("html_url", f"https://github.com/{owner}/{repo}/blob/main/{data.get('path', '')}"),
            "title": name,
            "content": raw,
            "cleaned_text": cleaned,
        }

    def _is_doc_file(self, name: str) -> bool:
        doc_extensions = (".md", ".mdx", ".rst", ".txt", ".markdown")
        skip_patterns = (".github", "node_modules", "__pycache__", ".git")
        return (
            name.lower().endswith(doc_extensions)
            and not any(p in name for p in skip_patterns)
        )

    async def _fetch_directory(self, owner: str, repo: str, path: str) -> list[dict]:
        data = await self._github_get(f"repos/{owner}/{repo}/contents/{path}")
        if not data or not isinstance(data, list):
            return []

        results = []
        for item in data:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "file":
                file_data = await self._process_github_file(owner, repo, item)
                if file_data:
                    results.append(file_data)
            elif item.get("type") == "dir":
                nested = await self._fetch_directory(owner, repo, item["path"])
                results.extend(nested)

        return results

    async def _fetch_wiki(self, owner: str, repo: str) -> list[dict]:
        data = await self._github_get(f"repos/{owner}/{repo}/wiki")
        # If wiki is disabled or not found, data will be None or a 404
        # The wiki API returns pages differently; fallback to scraping
        return []
