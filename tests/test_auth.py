
import secrets

import pytest
from fastapi.testclient import TestClient

from backend.app.cloud_main import app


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
        str(tmp_path / "test_users.db"),
    )
    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        secrets.token_hex(32),
    )

    with TestClient(app) as test_client:
        yield test_client


def employee_data():
    return {
        "full_name": "Test Employee",
        "email": "employee@example.com",
        "password": "TestEmployee@123",
        "registration_code": "test-registration-code",
    }


def register_employee(client):
    return client.post(
        "/auth/register",
        json=employee_data(),
    )


def login_employee(client):
    return client.post(
        "/auth/login",
        json={
            "email": "employee@example.com",
            "password": "TestEmployee@123",
        },
    )


def test_employee_registration(client):
    response = register_employee(client)

    assert response.status_code == 201
    user = response.json()["user"]
    assert user["role"] == "employee"
    assert "password_hash" not in user


def test_duplicate_registration(client):
    assert register_employee(client).status_code == 201
    assert register_employee(client).status_code == 409


def test_employee_login(client):
    register_employee(client)
    response = login_employee(client)

    assert response.status_code == 200
    assert "access_token" in response.json()
    assert response.json()["token_type"] == "bearer"


def test_wrong_password(client):
    register_employee(client)

    response = client.post(
        "/auth/login",
        json={
            "email": "employee@example.com",
            "password": "WrongPassword123",
        },
    )

    assert response.status_code == 401


def test_authenticated_profile(client):
    register_employee(client)
    token = login_employee(client).json()["access_token"]

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "employee"
    assert response.json()["email"] == "employee@example.com"
    assert "password_hash" not in response.json()


def test_missing_token(client):
    response = client.get("/auth/me")
    assert response.status_code == 401


def test_invalid_token(client):
    response = client.get(
        "/auth/me",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401


def test_registration_cannot_assign_admin(client):
    data = employee_data()
    data["role"] = "admin"

    response = client.post(
        "/auth/register",
        json=data,
    )

    assert response.status_code == 201
    assert response.json()["user"]["role"] == "employee"



def test_registration_without_code(client):
    data = employee_data()
    del data["registration_code"]

    response = client.post(
        "/auth/register", json=data
    )

    assert response.status_code == 403


def test_registration_with_wrong_code(client):
    data = employee_data()
    data["registration_code"] = "wrong-code"

    response = client.post(
        "/auth/register", json=data
    )

    assert response.status_code == 403


def test_registration_not_configured(
    client, monkeypatch
):
    monkeypatch.delenv(
        "EMPLOYEE_REGISTRATION_CODE",
        raising=False,
    )

    response = register_employee(client)

    assert response.status_code == 503


def test_demo_registration_disabled(
    client, monkeypatch
):
    monkeypatch.setenv("ENTERPRISE_MODE", "0")
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "1")

    response = register_employee(client)

    assert response.status_code == 404


def test_demo_login_disabled(client, monkeypatch):
    monkeypatch.setenv("ENTERPRISE_MODE", "0")
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "1")

    response = login_employee(client)

    assert response.status_code == 404


def test_conflicting_modes_reject_registration(
    client, monkeypatch
):
    monkeypatch.setenv("ENTERPRISE_MODE", "1")
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "1")

    response = register_employee(client)

    assert response.status_code == 503
