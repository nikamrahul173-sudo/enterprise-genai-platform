
import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager


@contextmanager
def get_user_connection():
    db_path = Path(
        os.getenv("CLOUD_USERS_DB", "data/cloud_users.db")
    )
    db_path.parent.mkdir(parents=True, exist_ok=True)

    db = sqlite3.connect(str(db_path), timeout=10)
    db.row_factory = sqlite3.Row

    try:
        with db:
            yield db
    finally:
        db.close()


def initialize_users():
    with get_user_connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'employee'
                    CHECK(role IN ('employee', 'admin')),
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
        """)


def create_user(full_name, email, password_hash):
    initialize_users()

    with get_user_connection() as db:
        cursor = db.execute("""
            INSERT INTO users
                (full_name, email, password_hash, role)
            VALUES (?, ?, ?, 'employee')
        """, (
            full_name.strip(),
            email.strip().lower(),
            password_hash,
        ))

        user_id = cursor.lastrowid

    return get_user_by_id(user_id)


def get_user_by_email(email):
    initialize_users()

    with get_user_connection() as db:
        row = db.execute(
            "SELECT * FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()

    return dict(row) if row else None



def get_user_by_id(user_id):
    initialize_users()

    with get_user_connection() as db:
        row = db.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()

    return dict(row) if row else None
