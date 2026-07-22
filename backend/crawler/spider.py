import re
from urllib.parse import urlparse, urljoin

import scrapy
from backend.crawler.items import DocItem

SKIP_EXTENSIONS = re.compile(
    r"\.(png|jpg|jpeg|gif|svg|webp|ico|css|js|json|xml|zip|tar|gz|pdf|mp4|mp3|woff2?|eot|ttf)(\?|#)?$",
    re.I,
)
LLMS_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


class DocSpider(scrapy.Spider):
    name = "docs"

    def __init__(self, url=None, use_playwright=False, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.start_url = url
        self.use_playwright = use_playwright
        hostname = urlparse(url).hostname if url else None
        self.allowed_domains = {hostname} if hostname else set()
        self._crawled_urls = set()

    def start_requests(self):
        base = self.start_url.rstrip("/")
        meta = {"playwright": True} if self.use_playwright else {}
        yield scrapy.Request(
            f"{base}/llms.txt",
            meta=meta,
            callback=self._handle_llms_txt,
            errback=self._err_fallback,
        )

    def _handle_llms_txt(self, response):
        if response.status != 200 or not response.text.strip():
            yield from self._start_link_crawl()
            return

        base = self.start_url.rstrip("/")
        pages = set()
        for match in LLMS_LINK.finditer(response.text):
            url = match.group(2)
            if url.startswith("/"):
                url = base + url
            parsed = urlparse(url)
            if not parsed.hostname or parsed.hostname in self.allowed_domains:
                pages.add(url)

        if not pages:
            yield from self._start_link_crawl()
            return

        self._crawled_urls = pages.copy()
        self.logger.info("Discovered %d pages from llms.txt", len(pages))

        meta = {"playwright": True} if self.use_playwright else {}
        for page_url in pages:
            yield scrapy.Request(
                page_url,
                meta=meta,
                callback=self._parse_page,
                errback=self._handle_error,
            )

    def _err_fallback(self, failure):
        self.logger.info("llms.txt unavailable, falling back to link crawl")
        yield from self._start_link_crawl()

    def _start_link_crawl(self):
        meta = {"playwright": True} if self.use_playwright else {}
        yield scrapy.Request(
            self.start_url,
            meta=meta,
            callback=self.parse,
            errback=self._handle_error,
        )

    def parse(self, response):
        yield self._make_item(response)
        yield from self._enqueue_subpages(response)

    def _parse_page(self, response):
        yield self._make_item(response)

    def _make_item(self, response):
        item = DocItem()
        item["url"] = response.url
        item["title"] = response.css("title::text").get(default="").strip()
        item["text"] = response.text
        item["links"] = []
        return item

    def _enqueue_subpages(self, response):
        for href in response.css("a::attr(href)").getall():
            absolute = urljoin(response.url, href.strip())
            if self._should_follow(absolute) and absolute not in self._crawled_urls:
                self._crawled_urls.add(absolute)
                meta = {"playwright": True} if self.use_playwright else {}
                yield scrapy.Request(
                    absolute,
                    meta=meta,
                    callback=self._parse_page,
                    errback=self._handle_error,
                )

    def _handle_error(self, failure):
        self.logger.warning("Failed: %s — %s", failure.request.url, failure.value)

    def _should_follow(self, url: str) -> bool:
        parsed = urlparse(url)
        if parsed.hostname and parsed.hostname not in self.allowed_domains:
            return False
        if parsed.fragment or not parsed.scheme.startswith("http"):
            return False
        path = parsed.path.rstrip("/")
        if not path or path == "/":
            return False
        if SKIP_EXTENSIONS.search(path):
            return False
        return True
