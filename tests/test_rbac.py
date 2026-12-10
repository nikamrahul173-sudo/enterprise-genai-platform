
import secrets

import pytest
from fastapi.testclient import TestClient

from backend.app.cloud_main import app
from backend.app.services.cloud_auth import hash_password
from backend.app.services.cloud_user_db import (
    initialize_users,
    get_user_connection,
)


@pytest.fixture(autouse=True)
def isolate_startup_configuration(monkeypatch):
    from backend.app import cloud_main

    monkeypatch.setattr(
        cloud_main,
        "validate_runtime_database_paths",
        lambda: None,
    )

@pytest.fixture
def client(tmp_path, monkeypatch):

    monkeypatch.setenv("ENTERPRISE_MODE", "1")
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "0")
    monkeypatch.setenv(
        "EMPLOYEE_REGISTRATION_CODE",
        "test-registration-code",
    )

    monkeypatch.setenv(
        "CLOUD_USERS_DB",
        str(tmp_path / "rbac_users.db"),
    )
    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        secrets.token_hex(32),
    )

    initialize_users()

    with get_user_connection() as db:
        db.execute(
            """
            INSERT INTO users
                (full_name, email, password_hash, role)
            VALUES (?, ?, ?, 'admin')
            """,
            (
                "Test Administrator",
                "admin@example.com",
                hash_password("TestAdmin@123"),
            ),
        )

    with TestClient(app) as test_client:
        yield test_client


def login(client, email, password):
    response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )

    assert response.status_code == 200
    return response.json()["access_token"]


def test_admin_endpoint_without_token(client):
    response = client.get("/auth/admin/check")

    assert response.status_code == 401


def test_employee_cannot_access_admin_endpoint(client):
    registration = client.post(
        "/auth/register",
                json={
            "full_name": "Test Employee",
            "email": "employee@example.com",
            "password": "TestEmployee@123",
            "registration_code": "test-registration-code",
        },
    )

    assert registration.status_code == 201

    token = login(
        client,
        "employee@example.com",
        "TestEmployee@123",
    )

    response = client.get(
        "/auth/admin/check",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


def test_admin_can_access_admin_endpoint(client):
    token = login(
        client,
        "admin@example.com",
        "TestAdmin@123",
    )

    response = client.get(
        "/auth/admin/check",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["user"]["role"] == "admin"
