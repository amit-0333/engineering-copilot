import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

REPO_OWNER = "fastapi"
REPO_NAME = "fastapi"
DISCUSSION_YEARS = 2  # how far back to fetch discussions

RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"

# Chunking. Tokens are estimated as characters divided by 4.
CHUNK_SIZE_TOKENS = 500
CHUNK_OVERLAP_TOKENS = 50
CHARS_PER_TOKEN = 4

# Retrieval
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
TOP_K = 5
CHROMA_DIR = ROOT / "chroma_db"

# LLM
LLM_TEMPERATURE = 0.0

# Eval settings
PRICE_IN_PER_M = 0.075    # dollars per million input tokens, check the Groq pricing page
PRICE_OUT_PER_M = 0.30    # dollars per million output tokens, check the Groq pricing page
LLM_CALL_PAUSE_S = 2.0    # pause after each real LLM call to stay under free tier limits

JUDGE_MODEL = os.getenv("JUDGE_MODEL", "llama-3.1-8b-instant")

# Reranker
RERANKER_MODEL = os.getenv("RERANKER_MODEL", "BAAI/bge-reranker-base")
RERANK_CANDIDATES = 30

# Retrieval tuning from phase 5, set after the experiments
DOCS_BOOST = 0.0
MAX_PER_URL = 0

DOCS_BOOST = 0.02
MAX_PER_URL = 2
REFUSAL_THRESHOLD = 0.72

# API settings
RATE_LIMIT_PER_MIN = 10
LOG_DB = ROOT / "logs" / "requests.db"

CHROMA_DIR = Path(os.getenv("CHROMA_DIR", ROOT / "chroma_db"))
RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "10"))
DAILY_CAP = int(os.getenv("DAILY_CAP", "200"))
LOG_DB = Path(os.getenv("LOG_DB", ROOT / "logs" / "requests.db"))