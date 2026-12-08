import hashlib
import json
import time
from src.config import ROOT, GROQ_MODEL, LLM_TEMPERATURE, LLM_CALL_PAUSE_S
from src.llm_client import generate

CACHE_FILE = ROOT / ".cache" / "llm_cache.jsonl"
_cache = None


def _load():
    global _cache
    if _cache is None:
        _cache = {}
        if CACHE_FILE.exists():
            with open(CACHE_FILE, encoding="utf-8") as f:
                for line in f:
                    row = json.loads(line)
                    _cache[row["key"]] = row["value"]
    return _cache


def cached_generate(messages, model=None):
    cache = _load()
    used = model or GROQ_MODEL
    raw = json.dumps([used, LLM_TEMPERATURE, messages], sort_keys=True)
    key = hashlib.sha256(raw.encode()).hexdigest()
    if key in cache:
        return cache[key], True
    start = time.time()
    out = generate(messages, model=used)
    out["llm_latency_s"] = round(time.time() - start, 2)
    cache[key] = out
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps({"key": key, "value": out}, ensure_ascii=False) + "\n")
    time.sleep(LLM_CALL_PAUSE_S)
    return out, False