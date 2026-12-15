import sqlite3, json, os
from datetime import datetime, timezone
from pathlib import Path
import tempfile

APP_DIR = Path(__file__).resolve().parent.parent
# Vercel's deployment filesystem is read-only. /tmp is writable, though it is
# ephemeral and scoped to a function instance. Keep the project-local database
# for normal local development.
if os.getenv("VERCEL"):
    # Vercel may also have DATABASE_PATH copied from .env.example (a relative
    # path), which would point into the read-only deployment directory. Keep
    # every SQLite path inside the writable temp directory on serverless.
    configured_name = Path(os.getenv("DATABASE_PATH", "supportgen.db")).name
    DB_PATH = str(Path(tempfile.gettempdir()) / (configured_name or "supportgen.db"))
else:
    DB_PATH = os.getenv("DATABASE_PATH", str(APP_DIR / "supportgen.db"))

def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            sources TEXT DEFAULT '[]',
            created_at TEXT NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer TEXT NOT NULL,
            email TEXT,
            subject TEXT NOT NULL,
            message TEXT NOT NULL,
            priority TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Open',
            created_at TEXT NOT NULL
        )""")

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def save_message(session_id, role, content, sources=None):
    with connect() as conn:
        conn.execute(
            "INSERT INTO messages(session_id, role, content, sources, created_at) VALUES(?,?,?,?,?)",
            (session_id, role, content, json.dumps(sources or []), now())
        )

def get_history(session_id, limit=60):
    with connect() as conn:
        rows = conn.execute(
            "SELECT role, content, sources, created_at FROM messages WHERE session_id=? ORDER BY id DESC LIMIT ?",
            (session_id, limit)
        ).fetchall()
    result = []
    for row in reversed(rows):
        result.append({"role": row["role"], "content": row["content"],
                       "sources": json.loads(row["sources"] or "[]"), "created_at": row["created_at"]})
    return result

def create_ticket(customer, email, subject, message, priority):
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO tickets(customer,email,subject,message,priority,status,created_at) VALUES(?,?,?,?,?,'Open',?)",
            (customer, email, subject, message, priority, now())
        )
        ticket_id = cur.lastrowid
    return {"id": ticket_id, "customer": customer, "email": email, "subject": subject,
            "message": message, "priority": priority, "status": "Open"}

def list_tickets():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM tickets ORDER BY id DESC LIMIT 100").fetchall()
    return [dict(row) for row in rows]
