
import sqlite3
from getpass import getpass

from backend.app.services.cloud_user_db import (
    initialize_users,
    get_user_connection,
)
from backend.app.services.cloud_auth import hash_password


def main():
    initialize_users()

    name = input("Administrator full name: ").strip()
    email = input("Administrator email: ").strip().lower()
    password = getpass("Administrator password: ")
    confirm = getpass("Confirm password: ")

    if len(name) < 2 or "@" not in email:
        print("Invalid name or email.")
        return

    if password != confirm:
        print("Passwords do not match.")
        return

    try:
        hashed = hash_password(password)
    except ValueError as exc:
        print(str(exc))
        return

    try:
        with get_user_connection() as db:
            db.execute(
                """
                INSERT INTO users
                    (full_name, email, password_hash, role)
                VALUES (?, ?, ?, 'admin')
                """,
                (name, email, hashed),
            )

        print("Administrator created successfully.")

    except sqlite3.IntegrityError:
        print("Email is already registered.")


if __name__ == "__main__":
    main()
