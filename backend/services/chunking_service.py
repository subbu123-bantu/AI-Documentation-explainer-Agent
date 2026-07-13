from langchain_text_splitters import RecursiveCharacterTextSplitter


_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=200,
    separators=["\n```\n", "\n\n", "\n", ". ", " ", ""],
)


def extract_sections(text: str) -> list[dict]:
    sections = []
    current_heading = "Introduction"
    current_lines = []

    for line in text.split("\n"):
        if line.startswith("## "):
            if current_lines:
                sections.append({
                    "heading": current_heading,
                    "content": "\n".join(current_lines).strip(),
                })
            current_heading = line[3:].strip()
            current_lines = []
        else:
            current_lines.append(line)

    if current_lines:
        sections.append({
            "heading": current_heading,
            "content": "\n".join(current_lines).strip(),
        })

    return sections


def chunk_text(text: str) -> list[str]:
    return _splitter.split_text(text)


def chunk_sections(text: str) -> list[dict]:
    sections = extract_sections(text)
    chunks = []
    for section in sections:
        section_chunks = _splitter.split_text(section["content"])
        for chunk in section_chunks:
            if chunk.strip():
                chunks.append({
                    "content": chunk.strip(),
                    "section": section["heading"],
                })
    return chunks
