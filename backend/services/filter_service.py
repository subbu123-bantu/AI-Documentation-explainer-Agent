import logging
import os

from langchain_groq import ChatGroq

logger = logging.getLogger(__name__)

_filter_model = ChatGroq(
    model="llama-3.1-8b-instant",
    temperature=0,
    max_tokens=10,
    api_key=os.getenv("GROQ_API_KEY"),
)

FILTER_PROMPT = (
    "You are a documentation crawler filter. Given a page URL, title, and a snippet of content, "
    "decide whether this page contains actual documentation, README, code reference, or technical "
    "guide content for a software project.\n\n"
    "Respond with ONLY a single word: YES or NO.\n\n"
    "YES if the page has meaningful technical documentation, README, API reference, "
    "developer guide, code examples, architecture docs, or setup instructions.\n"
    "NO if it is a landing page, marketing page, blog list, search results, user profile, "
    "pricing page, signup/login page, about page, generic company page, or has no substantive content.\n\n"
    "URL: {url}\n"
    "Title: {title}\n"
    "Content preview (first 1000 chars):\n{content_preview}"
)


async def is_relevant_page(url: str, title: str, content: str) -> bool:
    if not content.strip():
        return False

    preview = content[:1000]
    try:
        response = await _filter_model.ainvoke(FILTER_PROMPT.format(url=url, title=title, content_preview=preview))
        answer = response.content.strip().upper()
        return answer == "YES"
    except Exception as e:
        logger.warning("LLM filter failed for %s: %s — defaulting to relevant", url, e)
        return True
