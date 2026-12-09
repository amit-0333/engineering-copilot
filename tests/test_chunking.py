from src.ingest.chunk import split_blocks, chunk_record
from src.ingest.clean import clean_markdown, strip_template

CODE = "```python\ndef hello():\n\n    return 'hello world from fastapi'\n```"


def test_code_block_is_one_block_even_with_blank_line():
    blocks = split_blocks(f"# Title\n\nSome intro text.\n\n{CODE}\n\nAfter the code.")
    code_blocks = [text for kind, text in blocks if kind == "code"]
    assert code_blocks == [CODE]


def test_chunking_never_cuts_a_code_block():
    rec = {"title": "Title", "text": f"# Title\n\nAn intro paragraph that is long enough.\n\n{CODE}\n\nAfter."}
    pieces = chunk_record(rec, max_chars=80, overlap_chars=8)
    assert any(CODE in body for _, body in pieces)


def test_heading_anchor_is_removed():
    assert clean_markdown("# Background Tasks { #background-tasks }\n\nText here.") == "# Background Tasks\n\nText here."


def test_discussion_template_is_stripped():
    body = ("### First Check\n\n- [X] I searched the docs.\n\n### Description\n\nHow do I do X?\n\n"
            "### Operating System\n\nmacOS\n\n### FastAPI Version\n\n0.116.1")
    out = strip_template(body)
    assert "How do I do X?" in out
    assert "macOS" not in out and "0.116.1" not in out and "First Check" not in out