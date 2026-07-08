import scrapy
from backend.crawler.items import DocItem


class DocSpider(scrapy.Spider):
    name = "docs"

    def __init__(self, url=None, use_playwright=False, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.start_urls = [url] if url else []
        self.use_playwright = use_playwright

    def start_requests(self):
        for url in self.start_urls:
            meta = {"playwright": True} if self.use_playwright else {}
            yield scrapy.Request(url, meta=meta)

    def parse(self, response):
        item = DocItem()

        item["url"] = response.url
        item["title"] = response.css("title::text").get()
        item["text"] = response.text
        item["links"] = response.css("a::attr(href)").getall()

        yield item
