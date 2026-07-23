import re

from langchain_text_splitters import RecursiveCharacterTextSplitter

_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1500,
    chunk_overlap=300,
    separators=["\n```\n", "\n\n", "\n", ". ", " ", ""],
)

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)

_TABLE_ROW = re.compile(r"^\|.+\|$")
_TABLE_SEP = re.compile(r"^\|[-:| ]+\|$")


def extract_tables(text: str) -> list[str]:
    lines = text.split("\n")
    tables = []
    i = 0
    while i < len(lines):
        if _TABLE_ROW.match(lines[i]) and i + 2 < len(lines) and _TABLE_SEP.match(lines[i + 1]):
            table_lines = []
            while i < len(lines) and _TABLE_ROW.match(lines[i]):
                table_lines.append(lines[i])
                i += 1
            tables.append("\n".join(table_lines))
        else:
            i += 1
    return tables


def _replace_tables_with_placeholders(text: str) -> tuple[str, list[str]]:
    tables = extract_tables(text)
    for idx, table in enumerate(tables):
        placeholder = f"\n\n__TABLE_{idx}__\n\n"
        text = text.replace(table, placeholder, 1)
    return text, tables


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


def _split_content(content: str, heading: str, tables: list[str]) -> list[dict]:
    content, found_tables = _replace_tables_with_placeholders(content)
    all_tables = found_tables

    chunks = []
    placeholder_re = re.compile(r"__TABLE_(\d+)__")

    for part in _splitter.split_text(content):
        stripped = part.strip()
        if not stripped:
            continue

        def _replace_placeholder(m):
            idx = int(m.group(1))
            if idx < len(all_tables):
                return all_tables[idx]
            return m.group(0)

        restored = placeholder_re.sub(_replace_placeholder, stripped)
        chunks.append({
            "content": restored,
            "section": heading,
        })

    return chunks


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
        chunks.extend(_split_content(combined, heading, []))
    return chunks
