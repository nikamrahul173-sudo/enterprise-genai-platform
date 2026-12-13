from backend.app.services.cloud_postgres import postgres_enabled
import os
import re

from backend.app.services.cloud_auth import hash_password
from backend.app.services.cloud_user_db import (
    initialize_users,
    get_user_connection,
)


def bootstrap_cloud_admin():
    if os.getenv("ENTERPRISE_MODE", "0") != "1":
        return

    if os.getenv("PUBLIC_DEMO_MODE", "0") == "1":
        raise RuntimeError("Conflicting application modes.")

    name = os.getenv("BOOTSTRAP_ADMIN_NAME", "").strip()
    email = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "")

    if not any((name, email, password)):
        return

    if not all((name, email, password)):
        raise RuntimeError("Incomplete administrator configuration.")

    if not 2 <= len(name) <= 100:
        raise RuntimeError("Invalid administrator name.")

    if len(email) > 254 or not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+", email
    ):
        raise RuntimeError("Invalid administrator email.")

    if len(password) < 16 or len(password.encode("utf-8")) > 72:
        raise RuntimeError("Invalid administrator password length.")

    initialize_users()

    with get_user_connection() as db:
        if postgres_enabled():
            db.execute("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE")
        else:
            db.execute("BEGIN IMMEDIATE")

        existing = db.execute(
            "SELECT role, is_active FROM users WHERE email = ?",
            (email,),
        ).fetchone()

        if existing:
            if existing["role"] != "admin":
                raise RuntimeError(
                    "Administrator email belongs to an employee."
                )

            if not existing["is_active"]:
                raise RuntimeError(
                    "Bootstrap administrator is inactive."
                )

            return

        hashed = hash_password(password)

        db.execute(
            """
            INSERT INTO users
                (full_name, email, password_hash, role)
            VALUES (?, ?, ?, 'admin')
            """,
            (name, email, hashed),
        )

    print("Cloud administrator provisioned successfully.")
