import sqlite3
from pathlib import Path

from config import Config

SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"


def init_db():
    conn = sqlite3.connect(Config.DATABASE_PATH)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
        conn.commit()
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        return [row[0] for row in rows]
    finally:
        conn.close()


if __name__ == "__main__":
    tables = init_db()
    print("Database ready at:", Config.DATABASE_PATH)
    print("Tables:", ", ".join(tables))