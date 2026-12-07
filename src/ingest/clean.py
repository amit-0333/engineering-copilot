import json
import re
from src.config import RAW_DIR, PROCESSED_DIR
from src.ingest.download_docs import REPO_DIR

DOCS_DIR = REPO_DIR / "docs" / "en" / "docs"
SRC_DIR = REPO_DIR / "docs_src"
BASE_URL = "https://fastapi.tiangolo.com"

# Pages that are noise for a Q&A bot
EXCLUDE = {"release-notes.md", "contributing.md", "management-tasks.md", "management.md",
           "fastapi-people.md", "external-links.md", "newsletter.md", "translation-banner.md"}

# FastAPI docs write code examples as {* ../../docs_src/xxx.py hl[1] *}.
# We replace each with the real code so code blocks are kept.
INCLUDE_RE = re.compile(r"\{[*!]>?\s*(\S+).*?[*!]\}")


def inline_code(match):
    path = match.group(1)
    if "docs_src/" not in path:
        return match.group(0)
    f = SRC_DIR / path.split("docs_src/", 1)[1]
    if not f.exists():
        return ""
    lang = f.suffix.lstrip(".") or "text"
    return f"```{lang}\n{f.read_text(encoding='utf-8').rstrip()}\n```"


ANCHOR_RE = re.compile(r"\s*\{\s*#[^}]*\}")
CHECKLIST_RE = re.compile(r"^- \[[xX ]\].*$", flags=re.MULTILINE)
TEMPLATE_HEADINGS = ("### First Check", "### Commit to Help", "### Example Code",
                     "### Description", "### Operating System", "### Operating System Details",
                     "### FastAPI Version", "### Pydantic Version", "### Python Version",
                     "### Additional Context")


KEEP_SECTIONS = {"Example Code", "Description", "Additional Context"}
SECTION_RE = re.compile(r"^### (.+?)\s*$", flags=re.MULTILINE)


def strip_template(text):
    # Only touch bodies that use the FastAPI question template
    if "### First Check" not in text:
        return text
    # split gives: text before first heading, then heading, content, heading, content
    parts = SECTION_RE.split(text)
    kept = []
    if parts[0].strip():
        kept.append(parts[0].strip())
    for i in range(1, len(parts), 2):
        heading, content = parts[i].strip(), parts[i + 1].strip()
        if heading not in KEEP_SECTIONS:
            continue  # drops checklist, OS, versions and similar sections
        content = content.replace("_No response_", "").strip()
        # drop empty sections and tiny placeholder code like "code doesn't needed"
        if not content or (heading == "Example Code" and len(content) < 60):
            continue
        kept.append(f"{heading}:\n{content}")
    return "\n\n".join(kept)


def clean_markdown(text):
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.DOTALL)   # front matter
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)           # html comments
    text = INCLUDE_RE.sub(inline_code, text)                          # code includes
    text = re.sub(r"^\s*///.*$", "", text, flags=re.MULTILINE)        # admonition markers
    text = ANCHOR_RE.sub("", text)                                    # heading anchors
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def clean_docs():
    records = []
    for path in sorted(DOCS_DIR.rglob("*.md")):
        if path.name in EXCLUDE:
            continue
        text = clean_markdown(path.read_text(encoding="utf-8"))
        if len(text) < 100:
            continue
        rel = path.relative_to(DOCS_DIR).with_suffix("").as_posix()
        if rel.endswith("index"):
            rel = rel[: -len("index")].rstrip("/")
        url = f"{BASE_URL}/{rel}/" if rel else f"{BASE_URL}/"
        title_match = re.search(r"^# (.+)$", text, flags=re.MULTILINE)
        records.append({
            "id": f"doc:{rel or 'home'}",
            "source_type": "docs",
            "url": url,
            "title": title_match.group(1).strip() if title_match else rel,
            "headings": re.findall(r"^#{1,4} (.+)$", text, flags=re.MULTILINE),
            "date": None,
            "discussion_number": None,
            "answered": None,
            "text": text,
        })
    return records


def clean_discussions():
    records = []
    with open(RAW_DIR / "discussions.jsonl", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            question = clean_markdown(strip_template(d["body"] or ""))
            answer = clean_markdown(d["answer"]["body"] or "")
            if not question or not answer:
                continue
            records.append({
                "id": f"discussion:{d['number']}",
                "source_type": "discussion",
                "url": d["url"],
                "title": d["title"],
                "headings": [],
                "date": d["createdAt"],
                "discussion_number": d["number"],
                "answered": True,
                "category": d["category"]["name"] if d["category"] else None,
                "question": question,
                "answer": answer,
                "text": f"Question: {d['title']}\n\n{question}\n\nAccepted answer:\n{answer}",
            })
    return records


def save(records, name):
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    with open(PROCESSED_DIR / name, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    docs, discussions = clean_docs(), clean_discussions()
    save(docs, "docs.jsonl")
    save(discussions, "discussions.jsonl")
    print(f"Cleaned {len(docs)} doc pages and {len(discussions)} discussions.")