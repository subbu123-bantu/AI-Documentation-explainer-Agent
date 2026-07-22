import re

from langchain_text_splitters import RecursiveCharacterTextSplitter

_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1500,
    chunk_overlap=300,
    separators=["\n```\n", "\n\n", "\n", ". ", " ", ""],
)

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)


def extract_sections(text: str) -> list[dict]:
    sections = []
    pos = 0

    for match in _HEADING_RE.finditer(text):
        before = text[pos : match.start()].strip()
        if before:
            heading = sections[-1]["heading"] if sections else "Introduction"
            sections.append({"heading": heading, "content": before})

        sections.append({"heading": match.group(2).strip(), "content": ""})
        pos = match.end()

    rest = text[pos:].strip()
    if rest:
        heading = sections[-1]["heading"] if sections else "Introduction"
        sections.append({"heading": heading, "content": rest})

    merged = []
    for s in sections:
        if merged and merged[-1]["heading"] == s["heading"]:
            merged[-1]["content"] += "\n" + s["content"]
        else:
            merged.append(s)

    return merged


def chunk_text(text: str) -> list[str]:
    return _splitter.split_text(text)


def chunk_sections(text: str) -> list[dict]:
    sections = extract_sections(text)
    chunks = []
    for section in sections:
        heading = section["heading"]
        content = section["content"]
        if not content.strip():
            continue
        combined = f"# {heading}\n\n{content}" if heading != "Introduction" else content
        section_chunks = _splitter.split_text(combined)
        for chunk in section_chunks:
            stripped = chunk.strip()
            if stripped:
                chunks.append({
                    "content": stripped,
                    "section": heading,
                })
    return chunks
