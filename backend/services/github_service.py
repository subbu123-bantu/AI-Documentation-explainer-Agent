from backend.crawler.github import GitHubCrawler


async def crawl_github(url: str, token: str | None = None) -> dict:
    crawler = GitHubCrawler(token=token)
    results = await crawler.crawl(url)
    return {
        "url": url,
        "files_processed": len(results),
        "results": results,
    }
