import logging
import os
import re

from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langchain_groq import ChatGroq

logger = logging.getLogger(__name__)

_model = ChatGroq(
    model="llama-3.1-8b-instant",
    temperature=0.3,
    max_tokens=1024,
    api_key=os.getenv("GROQ_API_KEY"),
)

MIN_SCORE = 0.1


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


async def ask(question: str, context: list[dict], history: list[dict] | None = None) -> str:
    if _is_low_quality(context):
        return (
            "I couldn't find any relevant information in the indexed "
            "documentation to answer your question."
        )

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

    messages: list = [
        SystemMessage(
            content=(
                "You are a documentation assistant. Answer the user's question "
                "using ONLY the context provided below.\n\n"
                "RULES:\n"
                "- If the context does not contain the answer, say: "
                "\"I couldn't find any relevant information...\" "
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
            ),
        ),
    ]

    if history:
        for msg in history[-4:]:
            if msg["role"] == "user":
                messages.append(HumanMessage(content=msg["content"]))
            else:
                messages.append(AIMessage(content=msg["content"]))

    messages.append(
        HumanMessage(content=f"Context:\n{numbered_context}\n\nQuestion: {question}")
    )

    response = await _model.ainvoke(messages)
    answer = response.content.strip()

    if not answer or _is_refusal(answer):
        return (
            "I couldn't find any relevant information in the indexed "
            "documentation to answer your question."
        )

    return answer


def _is_refusal(answer: str) -> bool:
    patterns = [
        r"(?i)^i(?:'m| am) (?:not |unable to |unable )",
        r"(?i)^i (?:can't|cannot) (?:answer|find|determine)",
        r"(?i)(?:the provided context|the context above) (?:does not|doesn't) (?:contain|include|have)",
        r"(?i)^(?:sorry|unfortunately)[,\s]",
    ]
    return any(re.search(p, answer) for p in patterns)
