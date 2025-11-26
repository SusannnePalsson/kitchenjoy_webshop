import sqlite3
from contextlib import contextmanager
from pathlib import Path

# Bas-mappen är projektroten (en nivå upp från backend/)
BASE_DIR = Path(__file__).resolve().parent.parent
#BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "sp_kitchenjoy.db"


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()
