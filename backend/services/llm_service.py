import os

from groq import Groq

_client = Groq(api_key=os.getenv("GROQ_API_KEY"))


def ask(question: str, context: list[dict]) -> str:
    sources = "\n\n".join(
        f"[{r['title']}]({r['url']})\n{r['content']}" for r in context
    )

    response = _client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a documentation assistant. Answer the user's question "
                    "based only on the provided context. If the context doesn't contain "
                    "enough information, say so. Cite the source title and URL."
                ),
            },
            {
                "role": "user",
                "content": f"Context:\n{sources}\n\nQuestion: {question}",
            },
        ],
        temperature=0.3,
    )

    return response.choices[0].message.content
