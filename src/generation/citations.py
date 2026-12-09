import re

MARKER_RE = re.compile(r"\[(\d+)\]")
URL_RE = re.compile(r"https?://[^\s)\]>\"'`]+")
# Code fences and inline code are skipped, so things like items[5] in code are never touched
CODE_RE = re.compile(r"(```.*?```|`[^`\n]*`)", flags=re.DOTALL)


def check_citations(answer, hits):
    """Remove citation numbers that do not exist and links that were not retrieved."""
    answer = answer.replace("【", "[").replace("】", "]")  # some models use full-width brackets
    n = len(hits)
    allowed = {h["url"].rstrip("/") for h in hits}
    bad_markers, bad_urls, cited = set(), set(), set()
    parts = CODE_RE.split(answer)
    for i in range(0, len(parts), 2):  # even positions are normal text, odd positions are code
        text = parts[i]
        for m in MARKER_RE.findall(text):
            if 1 <= int(m) <= n:
                cited.add(int(m))
            else:
                bad_markers.add(int(m))
        text = MARKER_RE.sub(lambda m: m.group(0) if 1 <= int(m.group(1)) <= n else "", text)
        for u in URL_RE.findall(text):
            if u.rstrip(".,;:").rstrip("/") not in allowed:
                bad_urls.add(u)
                text = text.replace(u, "[link removed]")
        parts[i] = text
    return {"text": "".join(parts), "ok": not bad_markers and not bad_urls,
            "bad_markers": sorted(bad_markers), "bad_urls": sorted(bad_urls), "cited": sorted(cited)}