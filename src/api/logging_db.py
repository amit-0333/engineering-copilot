import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from src.config import LOG_DB

DB_PATH = LOG_DB

SCHEMA = """
CREATE TABLE IF NOT EXISTS requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT, question TEXT, answer TEXT, sources TEXT,
    refused INTEGER, citation_ok INTEGER,
    latency_s REAL, prompt_tokens INTEGER, completion_tokens INTEGER, cost_usd REAL
)
"""


def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db():
    with closing(_connect()) as con:
        con.execute(SCHEMA)
        con.commit()


def log_request(result):
    """Store one request: question, retrieved sources, latency, tokens and cost."""
    with closing(_connect()) as con:
        con.execute(SCHEMA)
        con.execute(
            "INSERT INTO requests (ts, question, answer, sources, refused, citation_ok, latency_s, "
            "prompt_tokens, completion_tokens, cost_usd) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (datetime.now(timezone.utc).isoformat(timespec="seconds"), result["question"], result["answer"],
             json.dumps([s["url"] for s in result["sources"]]), int(result["refused"]),
             int(result["citation_ok"]), result["latency_s"], result["prompt_tokens"],
             result["completion_tokens"], result["cost_usd"]))
        con.commit()