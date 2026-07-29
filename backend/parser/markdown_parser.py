import re


_CODE_BLOCK = re.compile(r"```(\w*)")
_HEADING = re.compile(r"^(#{1,6})\s+(.+)", re.MULTILINE)
_BULLET = re.compile(r"^(\s*)[-*+]\s+(.+)", re.MULTILINE)
_NUMBERED = re.compile(r"^(\s*)\d+[.)]\s+(.+)", re.MULTILINE)
_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
_HR = re.compile(r"^-{3,}$", re.MULTILINE)
_BLOCKQUOTE = re.compile(r"^>\s?(.*)$", re.MULTILINE)
_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_MDX_TAG = re.compile(
    r"</?(?:Steps|Tabs|Tab|Warning|Callout|Accordion|AccordionGroup|"
    r"Note|Tip|Info|Caution|Danger|Details|Summary|figure|figcaption|"
    r"section|article|nav|header|footer|aside|main)[^>]*>",
    re.I,
)
_TABLE_ROW = re.compile(r"^\|.+\|$")
_TABLE_SEP = re.compile(r"^\|[-:| ]+\|$")
_MERGE_BLANK = re.compile(r"\n{3,}")


def _handle_code_block(line: str, parts: list[str], in_code: bool) -> bool:
    if not line.lstrip().startswith("```"):
        return in_code
    if not in_code:
        match = _CODE_BLOCK.match(line.lstrip())
        language = match.group(1) if match else ""
        parts.append(f"```{language}")
        return True
    parts.append("```")
    return False


def _handle_table_line(line: str, parts: list[str], in_table: bool) -> bool:
    if _TABLE_ROW.match(line):
        if not in_table:
            parts.append("\n")
        parts.append(line)
        return True
    if in_table:
        parts.append("\n")
    return False


def _handle_structured_line(line: str, parts: list[str]) -> bool:
    heading = _HEADING.match(line)
    if heading:
        parts.append(f"\n{heading.group(1)} {heading.group(2).strip()}\n")
        return True

    bullet = _BULLET.match(line)
    if bullet:
        parts.append(f"{bullet.group(1)}- {bullet.group(2)}")
        return True

    numbered = _NUMBERED.match(line)
    if numbered:
        parts.append(f"{numbered.group(1)}- {numbered.group(2)}")
        return True

    bq = _BLOCKQUOTE.match(line)
    if bq:
        content = bq.group(1).strip()
        if content:
            parts.append(f"> {content}")
        return True

    if _HR.match(line.strip()):
        return True

    return False


def _process_text_line(line: str) -> str | None:
    s = line.strip()
    if not s:
        return None
    s = _IMAGE.sub(lambda m: m.group(1) or m.group(2), s)
    s = _LINK.sub(r"\1 (\2)", s)
    return s


def extract_text_from_markdown(markdown_text: str) -> str:
    text = _HTML_COMMENT.sub("", markdown_text)
    text = _MDX_TAG.sub("", text)

    parts: list[str] = []
    in_code = False
    in_table = False

    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            in_code = _handle_code_block(line, parts, in_code)
            continue

        if in_code:
            parts.append(line)
            continue

        was_table = _handle_table_line(line, parts, in_table)
        if was_table and _TABLE_ROW.match(line):
            in_table = True
            continue
        elif was_table:
            in_table = False
            continue

        if _handle_structured_line(line, parts):
            continue

        processed = _process_text_line(line)
        if processed is not None:
            parts.append(processed)

    if in_table:
        parts.append("\n")

    result = "\n".join(parts)
    result = _MERGE_BLANK.sub("\n\n", result)
    return result.strip()
