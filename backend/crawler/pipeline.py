import asyncio

from backend.parser.markdown_parser import extract_text_from_markdown
from backend.services.embedding_service import process_document


async def process_crawl_result(
    url: str, title: str, raw_html: str, content_type: str = ""
) -> dict:
    cleaned_text = None
    if "markdown" in content_type:
        cleaned_text = extract_text_from_markdown(raw_html)

    loop = asyncio.get_running_loop()

    def _sync_process():
        return process_document(
            url=url,
            title=title,
            raw_html=raw_html,
            cleaned_text=cleaned_text,
        )

    return await loop.run_in_executor(None, _sync_process)
