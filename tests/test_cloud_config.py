
import pytest

from backend.app.services.cloud_config import (
    validate_database_paths,
)


@pytest.fixture
def enterprise_config(monkeypatch, tmp_path):
    monkeypatch.setenv("ENTERPRISE_MODE", "1")
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "0")

    monkeypatch.setenv(
        "CLOUD_TICKETS_DB",
        str(tmp_path / "enterprise_tickets.db"),
    )

    monkeypatch.setenv(
        "CLOUD_RAG_DB",
        str(tmp_path / "enterprise_rag.db"),
    )

    monkeypatch.setenv(
        "CLOUD_USERS_DB",
        str(tmp_path / "cloud_users.db"),
    )

    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 64)


def test_valid_enterprise_configuration(
    enterprise_config,
):
    assert validate_database_paths() == "enterprise"


def test_conflicting_modes(
    enterprise_config, monkeypatch
):
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "1")

    with pytest.raises(RuntimeError):
        validate_database_paths()


def test_no_application_mode(
    enterprise_config, monkeypatch
):
    monkeypatch.setenv("ENTERPRISE_MODE", "0")

    with pytest.raises(RuntimeError):
        validate_database_paths()


def test_invalid_mode_value(
    enterprise_config, monkeypatch
):
    monkeypatch.setenv("ENTERPRISE_MODE", "invalid")

    with pytest.raises(RuntimeError):
        validate_database_paths()


def test_enterprise_rejects_demo_database(
    enterprise_config, monkeypatch
):
    monkeypatch.setenv(
        "CLOUD_TICKETS_DB",
        "data/cloud_tickets.db",
    )

    with pytest.raises(RuntimeError):
        validate_database_paths()


def test_enterprise_rejects_demo_rag_database(
    enterprise_config, monkeypatch
):
    monkeypatch.setenv(
        "CLOUD_RAG_DB",
        "data/cloud_rag.db",
    )

    with pytest.raises(RuntimeError):
        validate_database_paths()


def test_missing_jwt_secret(
    enterprise_config, monkeypatch
):
    monkeypatch.delenv(
        "JWT_SECRET_KEY", raising=False
    )

    with pytest.raises(RuntimeError):
        validate_database_paths()


def test_valid_public_demo_configuration(
    enterprise_config, monkeypatch
):
    monkeypatch.setenv("ENTERPRISE_MODE", "0")
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "1")

    monkeypatch.setenv(
        "CLOUD_TICKETS_DB",
        "data/cloud_tickets.db",
    )

    monkeypatch.setenv(
        "CLOUD_RAG_DB",
        "data/cloud_rag.db",
    )

    assert validate_database_paths() == "demo"


def test_demo_rejects_enterprise_database(
    enterprise_config, monkeypatch
):
    monkeypatch.setenv("ENTERPRISE_MODE", "0")
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "1")

    with pytest.raises(RuntimeError):
        validate_database_paths()


def test_duplicate_database_paths(
    enterprise_config, monkeypatch
):
    monkeypatch.setenv(
        "CLOUD_USERS_DB",
        "data/enterprise_tickets.db",
    )

    monkeypatch.setenv(
        "CLOUD_TICKETS_DB",
        "data/enterprise_tickets.db",
    )

    with pytest.raises(
        RuntimeError,
        match="Database paths must be distinct",
    ):
        validate_database_paths()



def test_runtime_database_paths(
    enterprise_config, monkeypatch
):
    import os
    from pathlib import Path

    from backend.app.services import cloud_ticket_db
    from backend.app.services import cloud_rag_service
    from backend.app.services.cloud_config import (
        validate_runtime_database_paths,
    )

    monkeypatch.setattr(
        cloud_ticket_db,
        "DB_PATH",
        Path(os.environ["CLOUD_TICKETS_DB"]),
    )

    monkeypatch.setattr(
        cloud_rag_service,
        "DB_PATH",
        Path(os.environ["CLOUD_RAG_DB"]),
    )

    assert validate_runtime_database_paths() == "enterprise"


@pytest.mark.parametrize("database", ["tickets", "rag"])
def test_runtime_database_mismatch(
    enterprise_config, monkeypatch, database
):
    import os
    from pathlib import Path

    from backend.app.services import cloud_ticket_db
    from backend.app.services import cloud_rag_service
    from backend.app.services.cloud_config import (
        validate_runtime_database_paths,
    )

    monkeypatch.setattr(
        cloud_ticket_db,
        "DB_PATH",
        Path(os.environ["CLOUD_TICKETS_DB"]),
    )

    monkeypatch.setattr(
        cloud_rag_service,
        "DB_PATH",
        Path(os.environ["CLOUD_RAG_DB"]),
    )

    module = (
        cloud_ticket_db
        if database == "tickets"
        else cloud_rag_service
    )

    monkeypatch.setattr(
        module,
        "DB_PATH",
        Path("data/incorrect.db"),
    )

    with pytest.raises(RuntimeError, match="mismatch"):
        validate_runtime_database_paths()
