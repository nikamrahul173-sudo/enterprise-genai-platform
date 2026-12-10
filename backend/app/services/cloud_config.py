
import os
from pathlib import Path


def validate_application_mode():
    enterprise = os.getenv("ENTERPRISE_MODE", "0")
    demo = os.getenv("PUBLIC_DEMO_MODE", "0")

    if enterprise not in {"0", "1"}:
        raise RuntimeError("Invalid ENTERPRISE_MODE.")

    if demo not in {"0", "1"}:
        raise RuntimeError("Invalid PUBLIC_DEMO_MODE.")

    if enterprise == demo:
        raise RuntimeError(
            "Exactly one application mode must be enabled."
        )

    return "enterprise" if enterprise == "1" else "demo"


def validate_database_paths():
    mode = validate_application_mode()

    tickets = Path(
        os.getenv(
            "CLOUD_TICKETS_DB",
            "data/cloud_tickets.db",
        )
    ).resolve()

    rag = Path(
        os.getenv(
            "CLOUD_RAG_DB",
            "data/cloud_rag.db",
        )
    ).resolve()

    users = Path(
        os.getenv(
            "CLOUD_USERS_DB",
            "data/cloud_users.db",
        )
    ).resolve()

    if len({tickets, rag, users}) != 3:
        raise RuntimeError(
            "Database paths must be distinct."
        )

    if mode == "enterprise":
        if tickets.name != "enterprise_tickets.db":
            raise RuntimeError(
                "Invalid enterprise ticket database."
            )

        if rag.name != "enterprise_rag.db":
            raise RuntimeError(
                "Invalid enterprise RAG database."
            )

        secret = os.getenv("JWT_SECRET_KEY", "")

        if len(secret.encode("utf-8")) < 32:
            raise RuntimeError(
                "Enterprise authentication is not configured."
            )

    else:
        if tickets.name != "cloud_tickets.db":
            raise RuntimeError(
                "Invalid public demo ticket database."
            )

        if rag.name != "cloud_rag.db":
            raise RuntimeError(
                "Invalid public demo RAG database."
            )

    return mode


def validate_runtime_database_paths():
    from backend.app.services import cloud_ticket_db
    from backend.app.services import cloud_rag_service

    mode = validate_database_paths()

    expected_tickets = Path(
        os.getenv(
            "CLOUD_TICKETS_DB",
            "data/cloud_tickets.db",
        )
    ).resolve()

    expected_rag = Path(
        os.getenv(
            "CLOUD_RAG_DB",
            "data/cloud_rag.db",
        )
    ).resolve()

    actual_tickets = Path(
        cloud_ticket_db.DB_PATH
    ).resolve()

    actual_rag = Path(
        cloud_rag_service.DB_PATH
    ).resolve()

    if actual_tickets != expected_tickets:
        raise RuntimeError(
            "Runtime ticket database mismatch."
        )

    if actual_rag != expected_rag:
        raise RuntimeError(
            "Runtime RAG database mismatch."
        )

    return mode
