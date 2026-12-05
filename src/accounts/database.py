"""Users, sessions, company profiles and saved chats in SQLite."""

from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import sqlite3


PASSWORD_ITERATIONS = 600_000
SESSION_LIFETIME = timedelta(days=7)
PROFILE_FIELDS = (
    "company_name", "sector", "stage", "team_size", "founding_year", "fx_exposure", "cash_floor", "notes",
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS company_profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    company_name TEXT NOT NULL,
    sector TEXT NOT NULL,
    stage TEXT NOT NULL,
    team_size INTEGER NOT NULL,
    founding_year INTEGER NOT NULL,
    fx_exposure TEXT NOT NULL,
    cash_floor REAL,
    notes TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_by_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS conversations_by_user ON conversations(user_id, updated_at);
CREATE INDEX IF NOT EXISTS messages_by_conversation ON messages(conversation_id, id);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    # needed for ON DELETE CASCADE
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(path)) as connection, connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.executescript(SCHEMA)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt}${digest.hex()}"


def password_matches(password: str, stored: str) -> bool:
    _, iterations, salt, expected = stored.split("$")
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations))
    return hmac.compare_digest(digest.hex(), expected)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def public_user(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "name": row["name"], "email": row["email"]}


def create_user(path: Path, name: str, email: str, password: str) -> dict | None:
    try:
        with closing(connect(path)) as connection, connection:
            cursor = connection.execute(
                "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (name, email, hash_password(password), now()),
            )
    except sqlite3.IntegrityError:
        return None
    return {"id": cursor.lastrowid, "name": name, "email": email}


def check_login(path: Path, email: str, password: str) -> dict | None:
    with closing(connect(path)) as connection:
        row = connection.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if row is None:
        # same time as a wrong password
        hash_password(password)
        return None
    return public_user(row) if password_matches(password, row["password_hash"]) else None


def create_session(path: Path, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    created = datetime.now(timezone.utc)
    with closing(connect(path)) as connection, connection:
        connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (created.isoformat(timespec="seconds"),))
        connection.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (token_hash(token), user_id, created.isoformat(timespec="seconds"),
             (created + SESSION_LIFETIME).isoformat(timespec="seconds")),
        )
    return token


def session_user(path: Path, token: str) -> dict | None:
    with closing(connect(path)) as connection:
        row = connection.execute(
            "SELECT users.* FROM sessions JOIN users ON users.id = sessions.user_id "
            "WHERE sessions.token_hash = ? AND sessions.expires_at > ?",
            (token_hash(token), now()),
        ).fetchone()
    return public_user(row) if row else None


def delete_session(path: Path, token: str) -> None:
    with closing(connect(path)) as connection, connection:
        connection.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))


def get_profile(path: Path, user_id: int) -> dict | None:
    with closing(connect(path)) as connection:
        row = connection.execute("SELECT * FROM company_profiles WHERE user_id = ?", (user_id,)).fetchone()
    return {field: row[field] for field in PROFILE_FIELDS} if row else None


def save_profile(path: Path, user_id: int, profile: dict) -> None:
    values = [profile[field] for field in PROFILE_FIELDS]
    assignments = ", ".join(f"{field} = excluded.{field}" for field in PROFILE_FIELDS)
    with closing(connect(path)) as connection, connection:
        connection.execute(
            f"INSERT INTO company_profiles (user_id, {', '.join(PROFILE_FIELDS)}, updated_at) "
            f"VALUES (?, {', '.join('?' for _ in PROFILE_FIELDS)}, ?) "
            f"ON CONFLICT (user_id) DO UPDATE SET {assignments}, updated_at = excluded.updated_at",
            (user_id, *values, now()),
        )


def list_conversations(path: Path, user_id: int) -> list[dict]:
    with closing(connect(path)) as connection:
        rows = connection.execute(
            "SELECT id, title, updated_at FROM conversations WHERE user_id = ? ORDER BY updated_at DESC, id DESC",
            (user_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def create_conversation(path: Path, user_id: int, title: str) -> dict:
    created = now()
    with closing(connect(path)) as connection, connection:
        cursor = connection.execute(
            "INSERT INTO conversations (user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (user_id, title, created, created),
        )
    return {"id": cursor.lastrowid, "title": title, "updated_at": created}


def conversation_messages(path: Path, user_id: int, conversation_id: int) -> list[dict] | None:
    with closing(connect(path)) as connection:
        owner = connection.execute(
            "SELECT 1 FROM conversations WHERE id = ? AND user_id = ?", (conversation_id, user_id),
        ).fetchone()
        if owner is None:
            return None
        rows = connection.execute(
            "SELECT question, answer FROM messages WHERE conversation_id = ? ORDER BY id", (conversation_id,),
        ).fetchall()
    return [{"question": row["question"], "answer": json.loads(row["answer"])} for row in rows]


def add_message(path: Path, user_id: int, conversation_id: int, question: str, answer: dict) -> bool:
    saved = now()
    with closing(connect(path)) as connection, connection:
        updated = connection.execute(
            "UPDATE conversations SET updated_at = ? WHERE id = ? AND user_id = ?",
            (saved, conversation_id, user_id),
        )
        if updated.rowcount == 0:
            return False
        connection.execute(
            "INSERT INTO messages (conversation_id, question, answer, created_at) VALUES (?, ?, ?, ?)",
            (conversation_id, question, json.dumps(answer, ensure_ascii=False), saved),
        )
    return True
