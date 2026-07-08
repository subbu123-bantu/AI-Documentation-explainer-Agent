
import scrapy


class DocItem(scrapy.Item):
    url = scrapy.Field()
    title = scrapy.Field()
    text = scrapy.Field()
    links = scrapy.Field()