import logging
import os
import re

from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langchain_groq import ChatGroq

from backend.services.retrieval_service import NO_ANSWER

logger = logging.getLogger(__name__)

_model = ChatGroq(
    model="llama-3.1-8b-instant",
    temperature=0,
    max_tokens=1024,
    api_key=os.getenv("GROQ_API_KEY"),
)

MIN_SCORE = 0.1

_GREETING_RE = re.compile(
    r"^(hi|hello|hey|good morning|good afternoon|good evening|"
    r"greetings|howdy|sup|yo|how are you|how's (it|everyone)|"
    r"what's up|whatsup)\b",
    re.I,
)


def _is_greeting(text: str) -> bool:
    return bool(_GREETING_RE.match(text.strip()))


def _truncate(text: str, max_chars: int = 3500) -> str:
    return text[:max_chars] + "..." if len(text) > max_chars else text


def _is_low_quality(context: list[dict]) -> bool:
    scores = [r.get("score", 0) for r in context]
    max_score = max(scores) if scores else 0

    if max_score < MIN_SCORE:
        logger.info(
            "Rejecting context: max_score=%.4f < MIN_SCORE=%.4f, scores=%s",
            max_score, MIN_SCORE, [round(s, 4) for s in scores]
        )
        return True

    return False


CONVERSATIONAL_PROMPT = (
    "You are a helpful documentation assistant. Your role is to help users "
    "understand technical documentation, code, and software concepts.\n\n"
    "RULES:\n"
    "- If the user is just greeting you or making small talk (e.g., 'hi', "
    "'hello', 'how are you'), respond warmly and ask how you can help with "
    "their documentation needs.\n"
    "- If the user asks a question that requires specific documentation, "
    "and no relevant documents are available, say exactly: "
    f"\"{NO_ANSWER}\"\n"
    "- Do NOT make up or guess any information about documentation.\n"
    "- Do NOT answer questions unrelated to software or documentation "
    "(e.g., weather, news, general knowledge).\n"
    "- Be concise and accurate."
)

DOCUMENTATION_PROMPT = (
    "You are a documentation assistant. Answer the user's question "
    "using ONLY the context provided below.\n\n"
    "RULES:\n"
    "- If the context does not contain the answer, say exactly: "
    f"\"{NO_ANSWER}\" "
    "Do NOT make up or guess any information.\n"
    "- Cite sources inline using the format "
    "**[Document Name — Source N]** where Document Name is the "
    "source document name and N is the source id number.\n"
    "- Use markdown formatting in your answer:\n"
    "  - `code` for inline code\n"
    "  - ```language for code blocks\n"
    "  - **bold** for key terms\n"
    "  - lists for steps or options\n"
    "  - markdown tables when presenting tabular data\n"
    "- When the context contains tables, read them carefully and "
    "reproduce the relevant rows in your answer using markdown table syntax.\n"
    "- Include code examples from the context when relevant.\n"
    "- Reference the section heading to provide context.\n"
    "- Be concise and accurate."
)


def _build_messages(question: str, context: list[dict], history: list[dict] | None) -> list:
    is_greeting = _is_greeting(question)
    has_context = (
        not is_greeting
        and bool(context)
        and not _is_low_quality(context)
    )

    system_content = DOCUMENTATION_PROMPT if has_context else CONVERSATIONAL_PROMPT
    messages: list = [SystemMessage(content=system_content)]

    if history:
        for msg in history[-4:]:
            if msg["role"] == "user":
                messages.append(HumanMessage(content=msg["content"]))
            else:
                messages.append(AIMessage(content=msg["content"]))

    if has_context:
        numbered_context = "\n\n".join(
            f"<source id=\"{i+1}\">\n"
            f"Document: {r['source']}\n"
            f"Title: {r['title']}\n"
            f"Section: {r['section']}\n"
            f"URL: {r['url']}\n"
            f"Content: {_truncate(r['content'])}\n"
            f"</source>"
            for i, r in enumerate(context)
        )
        messages.append(
            HumanMessage(content=f"Context:\n{numbered_context}\n\nQuestion: {question}")
        )
    else:
        messages.append(HumanMessage(content=question))

    return messages


async def ask(question: str, context: list[dict], history: list[dict] | None = None) -> str:
    messages = _build_messages(question, context, history)

    response = await _model.ainvoke(messages)
    answer = response.content.strip()

    if not answer or _is_refusal(answer):
        return NO_ANSWER

    return answer


def _is_refusal(answer: str) -> bool:
    patterns = [
        r"(?i)^i(?:'m| am) (?:not |unable to |unable )",
        r"(?i)^i (?:can't|cannot) (?:answer|find|determine)",
        r"(?i)(?:the provided context|the context above) (?:does not|doesn't) (?:contain|include|have)",
        r"(?i)^(?:sorry|unfortunately)[,\s]",
    ]
    return answer == NO_ANSWER or any(re.search(p, answer) for p in patterns)
