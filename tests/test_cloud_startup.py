
import secrets

import pytest
from fastapi.testclient import TestClient

from backend.app import cloud_main
from backend.app.services import cloud_ticket_db
from backend.app.services import cloud_rag_service


@pytest.fixture
def startup_config(tmp_path, monkeypatch):
    tickets = tmp_path / "enterprise_tickets.db"
    rag = tmp_path / "enterprise_rag.db"
    users = tmp_path / "cloud_users.db"

    monkeypatch.setenv("ENTERPRISE_MODE", "1")
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "0")

    monkeypatch.setenv("CLOUD_TICKETS_DB", str(tickets))
    monkeypatch.setenv("CLOUD_RAG_DB", str(rag))
    monkeypatch.setenv("CLOUD_USERS_DB", str(users))

    monkeypatch.setenv(
        "JWT_SECRET_KEY", secrets.token_hex(32)
    )

    monkeypatch.setattr(
        cloud_ticket_db, "DB_PATH", tickets
    )

    monkeypatch.setattr(
        cloud_rag_service, "DB_PATH", rag
    )


def test_valid_enterprise_startup(startup_config):
    with TestClient(cloud_main.app) as client:
        response = client.get("/healthz")
        assert response.status_code == 200


def test_conflicting_mode_startup(
    startup_config, monkeypatch
):
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "1")

    with pytest.raises(RuntimeError):
        with TestClient(cloud_main.app):
            pass


def test_missing_mode_startup(
    startup_config, monkeypatch
):
    monkeypatch.setenv("ENTERPRISE_MODE", "0")

    with pytest.raises(RuntimeError):
        with TestClient(cloud_main.app):
            pass


def test_invalid_database_startup(
    startup_config, monkeypatch
):
    monkeypatch.setenv(
        "CLOUD_TICKETS_DB", "data/cloud_tickets.db"
    )

    with pytest.raises(RuntimeError):
        with TestClient(cloud_main.app):
            pass


def test_missing_secret_startup(
    startup_config, monkeypatch
):
    monkeypatch.delenv(
        "JWT_SECRET_KEY", raising=False
    )

    with pytest.raises(RuntimeError):
        with TestClient(cloud_main.app):
            pass
