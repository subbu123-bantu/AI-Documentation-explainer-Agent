from backend.parser.markdown_parser import extract_text_from_markdown


def test_markdown_parser_headings():
    md = "## Hello World\n\nSome content\n\n### Sub heading\n\nMore content"
    result = extract_text_from_markdown(md)
    assert "Hello World" in result
    assert "Sub heading" in result
    assert "Some content" in result


def test_markdown_parser_code_blocks():
    md = "```python\nprint('hello')\n```\n\nText after"
    result = extract_text_from_markdown(md)
    assert "Text after" in result
    assert "```python" in result or "```" in result


def test_markdown_parser_lists():
    md = "- Item one\n- Item two\n- Item three"
    result = extract_text_from_markdown(md)
    assert "Item one" in result
    assert "Item two" in result
    assert "Item three" in result


def test_markdown_parser_numbered_list():
    md = "1. First\n2. Second\n3. Third"
    result = extract_text_from_markdown(md)
    assert "First" in result
    assert "Second" in result
    assert "Third" in result


def test_markdown_parser_plain_text():
    md = "Just a simple paragraph of text."
    result = extract_text_from_markdown(md)
    assert "Just a simple paragraph of text." in result


def test_markdown_parser_empty():
    result = extract_text_from_markdown("")
    assert result == ""
