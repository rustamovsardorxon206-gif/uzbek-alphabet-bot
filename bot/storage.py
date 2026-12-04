import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path("data/users.db")


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH, timeout=5.0) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                phone TEXT,
                first_seen TEXT NOT NULL,
                last_seen TEXT NOT NULL,
                messages_count INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        try:
            conn.execute(
                "ALTER TABLE users ADD COLUMN messages_count INTEGER NOT NULL DEFAULT 0"
            )
        except sqlite3.OperationalError:
            pass

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ad_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                message_id INTEGER NOT NULL,
                delete_at INTEGER NOT NULL
            )
            """
        )
        conn.commit()


def upsert_user(
    user_id: int,
    username: str | None,
    full_name: str | None,
    phone: str | None = None,
    inc_messages: bool = False,
) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    inc = 1 if inc_messages else 0
    with sqlite3.connect(DB_PATH, timeout=5.0) as conn:
        conn.execute(
            """
            INSERT INTO users (user_id, username, full_name, phone, first_seen, last_seen, messages_count)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                full_name = excluded.full_name,
                phone = COALESCE(excluded.phone, users.phone),
                last_seen = excluded.last_seen,
                messages_count = users.messages_count + ?
            """,
            (user_id, username, full_name, phone, now, now, inc, inc),
        )
        conn.commit()


def has_phone(user_id: int) -> bool:
    with sqlite3.connect(DB_PATH, timeout=5.0) as conn:
        row = conn.execute(
            "SELECT phone FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
        return bool(row and row[0])


def get_all_users() -> list[tuple]:
    with sqlite3.connect(DB_PATH, timeout=5.0) as conn:
        return conn.execute(
            """
            SELECT user_id, username, full_name, phone, first_seen, last_seen, messages_count
            FROM users
            ORDER BY last_seen DESC
            """
        ).fetchall()


def get_all_user_ids() -> list[int]:
    with sqlite3.connect(DB_PATH, timeout=5.0) as conn:
        rows = conn.execute("SELECT user_id FROM users").fetchall()
        return [int(r[0]) for r in rows]


def count_users() -> int:
    with sqlite3.connect(DB_PATH, timeout=5.0) as conn:
        row = conn.execute("SELECT COUNT(*) FROM users").fetchone()
        return int(row[0]) if row else 0


def count_phones() -> int:
    with sqlite3.connect(DB_PATH, timeout=5.0) as conn:
        row = conn.execute(
            "SELECT COUNT(*) FROM users WHERE phone IS NOT NULL AND phone != ''"
        ).fetchone()
        return int(row[0]) if row else 0


def clear_all_phones() -> int:
    with sqlite3.connect(DB_PATH, timeout=5.0) as conn:
        cur = conn.execute("UPDATE users SET phone = NULL WHERE phone IS NOT NULL")
        conn.commit()
        return cur.rowcount


def add_ad_message(chat_id: int, message_id: int, delete_at: int) -> None:
    with sqlite3.connect(DB_PATH, timeout=5.0) as conn:
        conn.execute(
            "INSERT INTO ad_messages (chat_id, message_id, delete_at) VALUES (?, ?, ?)",
            (chat_id, message_id, delete_at),
        )
        conn.commit()


def get_due_ad_messages(now_ts: int) -> list[tuple[int, int, int]]:
    with sqlite3.connect(DB_PATH, timeout=5.0) as conn:
        return conn.execute(
            "SELECT id, chat_id, message_id FROM ad_messages WHERE delete_at <= ?",
            (now_ts,),
        ).fetchall()


def delete_ad_message_record(record_id: int) -> None:
    with sqlite3.connect(DB_PATH, timeout=5.0) as conn:
        conn.execute("DELETE FROM ad_messages WHERE id = ?", (record_id,))
        conn.commit()
