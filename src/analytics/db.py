"""Database connection for the agent: read only, with no access to other files."""
import duckdb
from src.config import PROCESSED_DIR

DB_FILE = PROCESSED_DIR / "analytics.duckdb"


def connect_readonly(path=DB_FILE):
    if not path.exists():
        raise SystemExit("Run: python -m src.analytics.build_db")
    # read_only blocks writes. enable_external_access stops SQL from reading local files or URLs.
    con = duckdb.connect(str(path), read_only=True, config={"enable_external_access": False})
    # Nothing can switch the settings back on after this line
    con.execute("SET lock_configuration = true")
    return con