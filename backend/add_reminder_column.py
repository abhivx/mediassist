import sqlite3

from config import Config

conn = sqlite3.connect(Config.DATABASE_PATH)

columns = [row[1] for row in conn.execute("PRAGMA table_info(appointments)")]

if "reminder_sent_at" in columns:
    print("Column reminder_sent_at already exists, nothing to do.")
else:
    conn.execute("ALTER TABLE appointments ADD COLUMN reminder_sent_at TEXT")
    conn.commit()
    print("Column reminder_sent_at added.")

conn.close()