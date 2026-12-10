
import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.services.cloud_security import (
    AuthenticationRateLimitMiddleware,
)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("ENTERPRISE_MODE", "1")

    app = FastAPI()

    @app.post("/auth/login")
    def login():
        return {"message": "Login request"}

    @app.post("/auth/register")
    def register():
        return {"message": "Registration request"}

    app.add_middleware(
        AuthenticationRateLimitMiddleware
    )

    with TestClient(app) as test_client:
        yield test_client


def test_login_rate_limit(client):
    for _ in range(10):
        response = client.post("/auth/login")
        assert response.status_code == 200

    response = client.post("/auth/login")

    assert response.status_code == 429
    assert "Retry-After" in response.headers


def test_registration_rate_limit(client):
    for _ in range(5):
        response = client.post("/auth/register")
        assert response.status_code == 200

    response = client.post("/auth/register")

    assert response.status_code == 429


def test_independent_endpoint_limits(client):
    for _ in range(5):
        client.post("/auth/register")

    assert client.post("/auth/register").status_code == 429
    assert client.post("/auth/login").status_code == 200


def test_demo_mode_skips_auth_rate_limit(
    client, monkeypatch
):
    monkeypatch.setenv("ENTERPRISE_MODE", "0")

    for _ in range(12):
        response = client.post("/auth/login")
        assert response.status_code == 200
