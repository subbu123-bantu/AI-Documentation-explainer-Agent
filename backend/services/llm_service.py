import os

from groq import Groq

_client = Groq(api_key=os.getenv("GROQ_API_KEY"))


def ask(question: str, context: list[dict], history: list[dict] | None = None) -> str:
    sources = "\n\n".join(
        f"[{r['title']}]({r['url']})\n{r['content']}" for r in context
    )

    messages = [
        {
            "role": "system",
            "content": (
                "You are a documentation assistant. Answer the user's question "
                "clearly and concisely based only on the provided context. "
                "Write in plain text without markdown formatting, bullet points, "
                "or numbered lists. Do not use newlines in your response. "
                "If the context doesn't contain enough information, say so. "
                "Cite the source using the format [Source: Title]. "
                "Use the conversation history for context when the user refers "
                "to something mentioned earlier."
            ),
        },
    ]

    if history:
        for msg in history:
            messages.append({
                "role": "user" if msg["role"] == "user" else "assistant",
                "content": msg["content"],
            })

    messages.append({
        "role": "user",
        "content": f"Context:\n{sources}\n\nQuestion: {question}",
    })

    response = _client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=messages,
        temperature=0.7,
    )

    answer = response.choices[0].message.content
    return " ".join(answer.split())
