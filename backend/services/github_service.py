from backend.crawler.github import GitHubCrawler


async def crawl_github(url: str, token: str | None = None, user_id: int | None = None) -> dict:
    crawler = GitHubCrawler(token=token, user_id=user_id)
    results = await crawler.crawl(url)
    return {
        "url": url,
        "files_processed": len(results),
        "results": results,
    }


async def crawl_github_stream(url: str, token: str | None = None, user_id: int | None = None):
    crawler = GitHubCrawler(token=token, user_id=user_id)
    async for event in crawler.crawl_stream(url):
        yield event
