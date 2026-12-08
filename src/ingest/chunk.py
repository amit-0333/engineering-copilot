import json
import re
from src.config import PROCESSED_DIR, CHUNK_SIZE_TOKENS, CHUNK_OVERLAP_TOKENS, CHARS_PER_TOKEN

HEADING_RE = re.compile(r"^#{1,4} (.+)$")


def split_blocks(text):
    """Split markdown into blocks: headings, paragraphs and whole code fences.
    A code fence is one block, so a code example is never cut in half."""
    blocks = []
    current = []
    in_code = False

    def flush_text():
        if current:
            blocks.append(("text", "\n".join(current)))
            current.clear()

    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            if not in_code:
                flush_text()
                in_code = True
                current.append(line)
            else:
                current.append(line)
                blocks.append(("code", "\n".join(current)))
                current.clear()
                in_code = False
            continue
        if in_code:
            current.append(line)
            continue
        match = HEADING_RE.match(line)
        if match:
            flush_text()
            blocks.append(("heading", match.group(1).strip()))
        elif line.strip() == "":
            flush_text()
        else:
            current.append(line)
    flush_text()
    return blocks


def chunk_record(rec, max_chars, overlap_chars):
    """Pack blocks into chunks of about max_chars. Returns a list of (section, body)."""
    blocks = split_blocks(rec["text"])
    min_chars = max_chars // 3  # a heading only starts a new chunk if the current one is big enough
    pieces = []
    buf = []  # list of (kind, text)
    buf_len = 0
    section = rec["title"]
    buf_section = section

    def emit(carry):
        nonlocal buf, buf_len, buf_section
        if buf:
            pieces.append((buf_section, "\n\n".join(t for _, t in buf)))
        keep = []
        # overlap: repeat the last short paragraph at the start of the next chunk
        if carry and buf and buf[-1][0] == "text" and len(buf[-1][1]) <= overlap_chars:
            keep = [buf[-1]]
        buf = keep
        buf_len = sum(len(t) for _, t in buf)
        buf_section = section

    for kind, text in blocks:
        if kind == "heading":
            if buf_len >= min_chars:
                emit(carry=False)
            section = text
            text = "## " + text
            kind = "text"
        elif buf and buf_len + len(text) > max_chars:
            emit(carry=True)
        if not buf:
            buf_section = section
        buf.append((kind, text))
        buf_len += len(text)
    emit(carry=False)
    return [(s, b) for s, b in pieces if len(b) >= 40]


def fixed_pieces(rec, max_chars, overlap_chars):
    """Plain sliding window that ignores headings and code blocks. Used only as a comparison."""
    text = rec["text"]
    step = max_chars - overlap_chars
    pieces = []
    for start in range(0, len(text), step):
        body = text[start:start + max_chars]
        if len(body) >= 40:
            pieces.append((rec["title"], body))
        if start + max_chars >= len(text):
            break
    return pieces


def build_chunks(chunk_tokens=CHUNK_SIZE_TOKENS, chunking="heading"):
    max_chars = chunk_tokens * CHARS_PER_TOKEN
    overlap_chars = (chunk_tokens // 10) * CHARS_PER_TOKEN
    chunks = []
    for name in ("docs.jsonl", "discussions.jsonl"):
        with open(PROCESSED_DIR / name, encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                if chunking == "fixed":
                    pieces = fixed_pieces(rec, max_chars, overlap_chars)
                else:
                    pieces = chunk_record(rec, max_chars, overlap_chars)
                for i, (section, body) in enumerate(pieces):
                    header = rec["title"] if section == rec["title"] else f"{rec['title']} | {section}"
                    chunks.append({
                        "chunk_id": f"{rec['id']}#{i}",
                        "text": f"{header}\n\n{body}",
                        "source_type": rec["source_type"],
                        "url": rec["url"],
                        "title": rec["title"],
                        "section": section,
                        "date": rec.get("date"),
                        "discussion_number": rec.get("discussion_number"),
                        "answered": rec.get("answered"),
                    })
    return chunks


if __name__ == "__main__":
    chunks = build_chunks()
    lengths = sorted(len(c["text"]) for c in chunks)
    print(f"Chunks: {len(chunks)}")
    print(f"Chars min {lengths[0]}, median {lengths[len(lengths) // 2]}, max {lengths[-1]}")