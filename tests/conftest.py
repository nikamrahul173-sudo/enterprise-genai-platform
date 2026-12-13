import pytest

from backend.app.cloud_main import app
from backend.app.services import cloud_ticket_db
from backend.app.services import cloud_rag_service


@pytest.fixture(autouse=True)
def isolate_cloud_test_state(tmp_path, monkeypatch):
    monkeypatch.setenv("CLOUD_DB_BACKEND", "sqlite")
    monkeypatch.delenv("DATABASE_URL", raising=False)


    tickets_db = tmp_path / "cloud_tickets.db"
    rag_db = tmp_path / "cloud_rag.db"
    users_db = tmp_path / "cloud_users.db"

    monkeypatch.setenv("CLOUD_TICKETS_DB", str(tickets_db))
    monkeypatch.setenv("CLOUD_RAG_DB", str(rag_db))
    monkeypatch.setenv("CLOUD_USERS_DB", str(users_db))

    monkeypatch.setattr(
        cloud_ticket_db, "DB_PATH", tickets_db
    )

    monkeypatch.setattr(
        cloud_rag_service, "DB_PATH", rag_db
    )

    app.middleware_stack = None

    yield

    app.middleware_stack = None

from backend.app.services.cloud_ai_quota import enterprise_ai_quota


@pytest.fixture(autouse=True)
def reset_enterprise_ai_quota():

    enterprise_ai_quota.reset()

    yield

    enterprise_ai_quota.reset()
