from bs4 import BeautifulSoup, Tag


def extract_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")

    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()

    parts: list[str] = []
    for el in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "pre", "td", "th"]):
        text = el.get_text(separator=" ", strip=True)
        if not text:
            continue
        if isinstance(el, Tag) and el.name and el.name.startswith("h"):
            parts.append(f"\n## {text}\n")
        elif el.name == "pre":
            parts.append(f"\n```\n{text}\n```\n")
        else:
            parts.append(text)

    return "\n".join(parts)
