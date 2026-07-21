import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor
from scrapy.utils.reactor import install_reactor
import crochet
from scrapy.crawler import CrawlerRunner
from .spider import DocSpider
from .pipeline import ResultPipeline

BASE_SETTINGS = {
    "ITEM_PIPELINES": {
        "backend.crawler.pipeline.ResultPipeline": 300,
    },
    "LOG_ENABLED": False,
}

PLAYWRIGHT_SETTINGS = {
    **BASE_SETTINGS,
    "DOWNLOAD_HANDLERS": {
        "http": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
        "https": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
    },
    "PLAYWRIGHT_BROWSER_TYPE": "chromium",
}

_reactor_ready = threading.Event()


def _start_reactor():
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        install_reactor("twisted.internet.asyncioreactor.AsyncioSelectorReactor")

        crochet.setup()

        _reactor_ready.set()
        loop.run_forever()
    except Exception:
        _reactor_ready.set()


threading.Thread(target=_start_reactor, daemon=True).start()
_reactor_ready.wait()

_executor = ThreadPoolExecutor(max_workers=1)


def _setup_runner(use_playwright: bool) -> CrawlerRunner:
    settings = PLAYWRIGHT_SETTINGS if use_playwright else BASE_SETTINGS
    return CrawlerRunner(settings)


def _run_crawl(url: str, use_playwright: bool) -> list[dict]:
    runner = _setup_runner(use_playwright)

    @crochet.wait_for(timeout=120.0)
    def _crawl():
        return runner.crawl(DocSpider, url=url, use_playwright=use_playwright)

    ResultPipeline.clear()
    _crawl()
    return ResultPipeline.get_results()


async def crawl(url: str, use_playwright: bool = False) -> list[dict]:
    return await asyncio.get_running_loop().run_in_executor(
        _executor, _run_crawl, url, use_playwright
    )
