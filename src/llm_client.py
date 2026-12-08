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


def generate(messages, max_retries=8, model=None):
    """Call the LLM with retry and backoff on short rate limits.
    A daily limit cannot be fixed by waiting a few seconds, so it stops immediately."""
    for attempt in range(max_retries):
        try:
            resp = get_client().chat.completions.create(
                model=model or GROQ_MODEL, messages=messages,
                temperature=LLM_TEMPERATURE, max_completion_tokens=2048)
            return {
                "text": (resp.choices[0].message.content or "").strip(),
                "prompt_tokens": resp.usage.prompt_tokens,
                "completion_tokens": resp.usage.completion_tokens,
            }
        except RateLimitError as e:
            if "TPD" in str(e) or "per day" in str(e):
                raise SystemExit("Daily token limit reached for this model. "
                                 "Progress is cached, rerun the same command later.")
            wait = min(2 ** attempt, 60)
            print(f"Rate limited, retrying in {wait}s")
            time.sleep(wait)
        except APIConnectionError:
            time.sleep(min(2 ** attempt, 60))
    raise RuntimeError("LLM kept failing after retries")