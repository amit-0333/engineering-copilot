import time
from groq import Groq, RateLimitError, APIConnectionError
from src.config import GROQ_API_KEY, GROQ_MODEL, LLM_TEMPERATURE

_client = None


def get_client():
    global _client
    if _client is None:
        if not GROQ_API_KEY:
            raise SystemExit("GROQ_API_KEY missing in .env")
        _client = Groq(api_key=GROQ_API_KEY)
    return _client


def generate(messages, max_retries=5):
    """Call the LLM with retry and exponential backoff on rate limits.
    To swap providers later, only this file needs to change."""
    for attempt in range(max_retries):
        try:
            resp = get_client().chat.completions.create(
                model=GROQ_MODEL, messages=messages,
                temperature=LLM_TEMPERATURE, max_completion_tokens=2048)
            return {
                "text": (resp.choices[0].message.content or "").strip(),
                "prompt_tokens": resp.usage.prompt_tokens,
                "completion_tokens": resp.usage.completion_tokens,
            }
        except (RateLimitError, APIConnectionError) as e:
            wait = 2 ** attempt
            print(f"LLM call failed ({type(e).__name__}), retrying in {wait}s")
            time.sleep(wait)
    raise RuntimeError("LLM kept failing after retries")