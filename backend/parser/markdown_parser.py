import re


def extract_text_from_markdown(markdown_text: str) -> str:
    parts: list[str] = []
    in_code_block = False

    for line in markdown_text.split("\n"):
        stripped = line.strip()

        if stripped.startswith("```"):
            in_code_block = not in_code_block
            continue

        if in_code_block:
            continue

        heading_match = re.match(r"^(#{1,6})\s+(.+)$", stripped)
        if heading_match:
            parts.append(f"\n## {heading_match.group(2)}\n")
            continue

        if stripped.startswith("- ") or stripped.startswith("* "):
            parts.append(stripped[2:])
            continue

        if re.match(r"^\d+\.\s", stripped):
            parts.append(re.sub(r"^\d+\.\s", "", stripped))
            continue

        if stripped:
            parts.append(stripped)

    return "\n".join(parts)
