import re


_CODE_BLOCK = re.compile(r"```(\w*)")
_HEADING = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)
_BULLET = re.compile(r"^(\s*)[-*+]\s+(.+)$", re.MULTILINE)
_NUMBERED = re.compile(r"^(\s*)\d+[.)]\s+(.+)$", re.MULTILINE)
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


def extract_text_from_markdown(markdown_text: str) -> str:
    text = markdown_text
    text = _HTML_COMMENT.sub("", text)
    text = _MDX_TAG.sub("", text)

    parts: list[str] = []
    in_code = False
    in_table = False

    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            if not in_code:
                match = _CODE_BLOCK.match(line.lstrip())
                language = match.group(1) if match else ""
                parts.append(f"```{language}")
                in_code = True
            else:
                parts.append("```")
                in_code = False
            continue

        if in_code:
            parts.append(line)
            continue

        if _TABLE_ROW.match(line):
            if not in_table:
                parts.append("\n")
                in_table = True
            parts.append(line)
            continue
        else:
            if in_table:
                parts.append("\n")
                in_table = False

        heading = _HEADING.match(line)
        if heading:
            parts.append(f"\n{heading.group(1)} {heading.group(2).strip()}\n")
            continue

        bullet = _BULLET.match(line)
        if bullet:
            parts.append(f"{bullet.group(1)}- {bullet.group(2)}")
            continue

        numbered = _NUMBERED.match(line)
        if numbered:
            parts.append(f"{numbered.group(1)}- {numbered.group(2)}")
            continue

        bq = _BLOCKQUOTE.match(line)
        if bq:
            content = bq.group(1).strip()
            if content:
                parts.append(f"> {content}")
            continue

        if _HR.match(line.strip()):
            continue

        s = line.strip()
        if s:
            s = _IMAGE.sub(lambda m: m.group(1) or m.group(2), s)
            s = _LINK.sub(r"\1 (\2)", s)
            parts.append(s)

    if in_table:
        parts.append("\n")

    result = "\n".join(parts)
    result = _MERGE_BLANK.sub("\n\n", result)
    return result.strip()
