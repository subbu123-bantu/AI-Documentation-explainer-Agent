import re

from langchain_text_splitters import RecursiveCharacterTextSplitter

_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1500,
    chunk_overlap=300,
    separators=["\n\n", "\n", ". ", " ", ""],
)

_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)(?:\s+#+\s*)?$", re.MULTILINE)
_HTML_HEADING_RE = re.compile(
    r"<h([1-6])(?:\s+[^>]*)?>(.*?)</h\1>", re.IGNORECASE | re.DOTALL
)
_CODE_BLOCK_RE = re.compile(r"```[\s\S]*?```|`[^`\n]+`")
_TABLE_ROW = re.compile(r"^\|.+\|$")
_TABLE_SEP = re.compile(r"^\|[-:| ]+\|$")


def _protect_code_blocks(text: str) -> tuple[str, list[str]]:
    blocks = []
    def _repl(m):
        idx = len(blocks)
        placeholder = f"\x00CODE_{idx}\x00"
        blocks.append(m.group(0))
        return placeholder
    protected = _CODE_BLOCK_RE.sub(_repl, text)
    return protected, blocks


def _restore_code_blocks(text: str, blocks: list[str]) -> str:
    for idx, block in enumerate(blocks):
        text = text.replace(f"\x00CODE_{idx}\x00", block)
    return text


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


def _protect_tables(text: str) -> tuple[str, list[str]]:
    tables = extract_tables(text)
    for idx, table in enumerate(tables):
        text = text.replace(table, f"\x00TABLE_{idx}\x00", 1)
    return text, tables


def _detect_headings(text: str) -> list[tuple[int, int, str]]:
    headings = []
    for m in _MD_HEADING_RE.finditer(text):
        level = len(m.group(1))
        title = m.group(2).strip()
        headings.append((m.start(), m.end(), level, title))

    for m in _HTML_HEADING_RE.finditer(text):
        level = int(m.group(1))
        title = m.group(2).strip()
        headings.append((m.start(), m.end(), level, title))

    headings.sort(key=lambda x: x[0])
    return headings


def _build_sections(text: str) -> list[dict]:
    protected, code_blocks = _protect_code_blocks(text)
    protected, tables = _protect_tables(protected)

    headings = _detect_headings(protected)
    if not headings:
        return [{"heading": "Introduction", "content": _restore_code_blocks(protected, code_blocks)}]

    heading_stack: list[tuple[int, str]] = []
    sections = []
    pos = 0

    for start, end, level, title in headings:
        before = protected[pos:start].strip()
        if before:
            restored = _restore_code_blocks(before, code_blocks)
            current_path = " > ".join(h for _, h in heading_stack) if heading_stack else "Introduction"
            sections.append({"heading": current_path, "content": restored})

        while heading_stack and heading_stack[-1][0] >= level:
            heading_stack.pop()
        heading_stack.append((level, title))

        pos = end

    rest = protected[pos:].strip()
    if rest:
        restored = _restore_code_blocks(rest, code_blocks)
        current_path = " > ".join(h for _, h in heading_stack) if heading_stack else "Introduction"
        sections.append({"heading": current_path, "content": restored})

    merged = []
    for s in sections:
        if merged and merged[-1]["heading"] == s["heading"]:
            merged[-1]["content"] += "\n\n" + s["content"]
        else:
            merged.append(s)

    return merged


def _split_long_content(content: str, heading: str) -> list[dict]:
    protected, code_blocks = _protect_code_blocks(content)
    protected, tables = _protect_tables(protected)

    chunks = []
    for part in _splitter.split_text(protected):
        stripped = part.strip()
        if not stripped:
            continue
        restored = _restore_code_blocks(stripped, code_blocks)
        chunks.append({"content": restored, "section": heading})

    return chunks


def chunk_sections(text: str) -> list[dict]:
    sections = _build_sections(text)
    chunks = []
    for section in sections:
        heading = section["heading"]
        content = section["content"]
        if not content.strip():
            continue
        if len(content) > 2000:
            chunks.extend(_split_long_content(content, heading))
        else:
            chunks.append({"content": content, "section": heading})
    return chunks
