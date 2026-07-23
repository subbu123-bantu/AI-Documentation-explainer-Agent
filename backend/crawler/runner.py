import logging

from crawl4ai import AsyncWebCrawler, CrawlerRunConfig
from crawl4ai.deep_crawling import BFSDeepCrawlStrategy

from backend.services.embedding_service import process_crawl_result
from backend.services.crawler_service import discover_pages_from_llms, MAX_PAGES
from backend.services.filter_service import is_relevant_page

logger = logging.getLogger(__name__)


async def crawl(url: str, user_id: int) -> list[dict]:
    results: list[dict] = []
    async for _ in _crawl_stream(url, results, user_id):
        pass
    return results


async def _crawl_stream(url: str, results: list[dict] | None = None, user_id: int | None = None):
    if results is None:
        results = []

    yield {"type": "discovering", "message": f"Starting crawl of {url}..."}

    llms_pages = await discover_pages_from_llms(url)

    if llms_pages:
        pages_list = list(llms_pages)[:MAX_PAGES]
        total = len(pages_list)
        yield {"type": "discovered", "count": total, "message": f"Found {total} page(s) from llms.txt"}
        yield {"type": "info", "message": f"Crawling with crawl4ai ({total} pages)..."}

        run_config = CrawlerRunConfig(stream=True, verbose=False, word_count_threshold=0)

        async with AsyncWebCrawler() as crawler:
            completed = 0
            async for result in await crawler.arun_many(pages_list, config=run_config):
                completed += 1
                if not result.success:
                    yield {"type": "error", "url": result.url, "error": result.error_message, "index": completed, "total": total}
                    continue

                title = result.metadata.get("title", "") if result.metadata else ""
                markdown = result.markdown or "" if hasattr(result, "markdown") else ""

                yield {"type": "fetching", "url": result.url, "index": completed, "total": total}

                if not await is_relevant_page(result.url, title, markdown):
                    yield {"type": "filtered", "url": result.url, "title": title, "index": completed, "total": total}
                    continue

                processed = await process_crawl_result(
                    url=result.url,
                    title=title,
                    markdown=markdown,
                    user_id=user_id,
                )
                entry = {"url": result.url, "title": title, "_processed": processed}
                results.append(entry)
                yield {"type": "processed", "url": result.url, "title": title, "document_id": processed.get("document_id"), "chunks": processed.get("chunks"), "index": completed, "total": total}
    else:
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

        async with AsyncWebCrawler() as crawler:
            completed = 0
            async for result in await crawler.arun(url, config=config):
                if not result.success:
                    yield {"type": "error", "url": result.url, "error": result.error_message}
                    continue

                completed += 1
                title = result.metadata.get("title", "") if result.metadata else ""
                markdown = result.markdown or "" if hasattr(result, "markdown") else ""

                yield {"type": "fetching", "url": result.url, "index": completed, "total": "?"}

                if not await is_relevant_page(result.url, title, markdown):
                    yield {"type": "filtered", "url": result.url, "title": title, "index": completed, "total": "?"}
                    continue

                processed = await process_crawl_result(
                    url=result.url,
                    title=title,
                    markdown=markdown,
                    user_id=user_id,
                )
                entry = {"url": result.url, "title": title, "_processed": processed}
                results.append(entry)
                yield {"type": "processed", "url": result.url, "title": title, "document_id": processed.get("document_id"), "chunks": processed.get("chunks"), "index": completed, "total": "?"}

    yield {"type": "done", "results": results, "message": f"Crawled {len(results)} page(s)"}
