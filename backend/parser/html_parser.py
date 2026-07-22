from bs4 import BeautifulSoup, Tag


_HEADING_MAP = {"h1": "#", "h2": "##", "h3": "###", "h4": "####", "h5": "#####", "h6": "######"}


def extract_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")

    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript"]):
        tag.decompose()

    parts: list[str] = []

    for el in soup.find_all(
        ["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "pre", "table", "a", "code"]
    ):
        if isinstance(el, Tag) and el.name in _HEADING_MAP:
            parts.append(f"\n{_HEADING_MAP[el.name]} {el.get_text(separator=' ', strip=True)}\n")

        elif el.name == "pre":
            code_tag = el.find("code")
            lang = ""
            for cls in el.get("class", []):
                if cls.startswith("language-"):
                    lang = cls[9:]
                    break
            if code_tag:
                parts.append(f"\n```{lang}\n{code_tag.get_text()}\n```\n")
            else:
                parts.append(f"\n```\n{el.get_text()}\n```\n")

        elif el.name == "table":
            rows = []
            for tr in el.find_all("tr"):
                cells = [td.get_text(separator=" ", strip=True) for td in tr.find_all(["td", "th"])]
                if cells:
                    rows.append(" | ".join(cells))
            if rows:
                parts.append("\n" + "\n".join(rows) + "\n")

        elif el.name == "a":
            href = el.get("href", "")
            text = el.get_text(separator=" ", strip=True)
            if text and href and not href.startswith("#"):
                parts.append(f"[{text}]({href})")

        elif el.name in ("p", "li"):
            text = el.get_text(separator=" ", strip=True)
            if text:
                prefix = "- " if el.name == "li" else ""
                parts.append(f"{prefix}{text}")

    return "\n".join(parts)
