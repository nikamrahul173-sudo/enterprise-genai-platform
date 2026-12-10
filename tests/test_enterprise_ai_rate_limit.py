import pytest

from types import SimpleNamespace

from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from fastapi.middleware.cors import CORSMiddleware

from backend.app.services import cloud_auth
from backend.app.services import cloud_ai_quota as quota_module

from backend.app.services.cloud_ai_quota import (
    enterprise_ai_quota,
    require_ai_user,
    require_ai_admin,
)


@pytest.fixture
def client(monkeypatch):

    monkeypatch.setenv("ENTERPRISE_MODE", "1")
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "0")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-" * 5)

    def fake_user_lookup(user_id):
        return {
            "id": user_id,
            "role": "admin" if user_id == 1 else "employee",
            "is_active": user_id != 99,
        }

    monkeypatch.setattr(
        cloud_auth, "get_user_by_id", fake_user_lookup
    )

    app = FastAPI()

    @app.post("/chat")
    @app.post("/rag/chat")
    def ai_endpoint(user=Depends(require_ai_user)):
        return {"status": "ok"}

    @app.post("/tickets/analyze")
    @app.post("/tickets/1/analyze")
    def admin_ai_endpoint(user=Depends(require_ai_admin)):
        return {"status": "ok"}

    @app.get("/healthz")
    def health():
        return {"status": "healthy"}

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:5500"],
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Retry-After"],
    )

    return TestClient(app)


def headers(user_id=1):
    token = cloud_auth.create_access_token({"id": user_id})
    return {"Authorization": f"Bearer {token}"}


def test_ai_requests_allowed(client):
    for _ in range(30):
        assert client.post(
            "/chat", headers=headers()
        ).status_code == 200


def test_hourly_ai_limit(client):
    for _ in range(30):
        client.post("/chat", headers=headers())

    response = client.post("/chat", headers=headers())

    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) > 0


def test_shared_ai_endpoint_limit(client):
    for _ in range(10):
        for path in (
            "/chat", "/rag/chat", "/tickets/analyze"
        ):
            assert client.post(
                path, headers=headers()
            ).status_code == 200

    assert client.post(
        "/tickets/1/analyze", headers=headers()
    ).status_code == 429


def test_health_endpoint_unaffected(client):
    for _ in range(30):
        client.post("/chat", headers=headers())

    assert client.get("/healthz").status_code == 200


def test_rate_limit_cors_headers(client):
    for _ in range(30):
        client.post("/chat", headers=headers())

    request_headers = headers()
    request_headers["Origin"] = "http://127.0.0.1:5500"

    response = client.post(
        "/chat", headers=request_headers
    )

    assert response.status_code == 429

    assert response.headers[
        "access-control-allow-origin"
    ] == "http://127.0.0.1:5500"

    assert "retry-after" in response.headers[
        "access-control-expose-headers"
    ].lower()


def test_enterprise_limiter_disabled_in_demo(
    client, monkeypatch
):
    monkeypatch.setenv("ENTERPRISE_MODE", "0")
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "1")

    for _ in range(35):
        assert client.post("/chat").status_code == 200

    assert len(enterprise_ai_quota.global_requests) == 0


def test_unauthenticated_requests_do_not_consume_quota(client):
    for _ in range(35):
        assert client.post("/chat").status_code == 401

    assert len(enterprise_ai_quota.global_requests) == 0

    assert client.post(
        "/chat", headers=headers()
    ).status_code == 200


def test_invalid_tokens_do_not_consume_quota(client):
    response = client.post(
        "/chat",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401
    assert len(enterprise_ai_quota.global_requests) == 0


def test_inactive_user_does_not_consume_quota(client):
    response = client.post("/chat", headers=headers(99))

    assert response.status_code == 401
    assert len(enterprise_ai_quota.global_requests) == 0


def test_forbidden_requests_do_not_consume_quota(client):
    for _ in range(35):
        assert client.post(
            "/tickets/analyze", headers=headers(2)
        ).status_code == 403

    assert len(enterprise_ai_quota.global_requests) == 0

    assert client.post(
        "/chat", headers=headers(2)
    ).status_code == 200


def test_independent_user_quotas(client):
    for _ in range(30):
        client.post("/chat", headers=headers(2))

    assert client.post(
        "/chat", headers=headers(2)
    ).status_code == 429

    assert client.post(
        "/chat", headers=headers(3)
    ).status_code == 200


def test_global_daily_limit(client):
    for user_id in range(1, 11):
        for _ in range(30):
            assert client.post(
                "/chat", headers=headers(user_id)
            ).status_code == 200

    response = client.post(
        "/chat", headers=headers(11)
    )

    assert response.status_code == 429
    assert "Daily" in response.json()["detail"]
    assert len(enterprise_ai_quota.global_requests) == 300


def test_hourly_quota_expiration(client, monkeypatch):
    clock = [10000.0]

    monkeypatch.setattr(
        quota_module,
        "time",
        SimpleNamespace(monotonic=lambda: clock[0]),
    )

    for _ in range(30):
        client.post("/chat", headers=headers())

    assert client.post(
        "/chat", headers=headers()
    ).status_code == 429

    clock[0] += 3600

    assert client.post(
        "/chat", headers=headers()
    ).status_code == 200


def test_daily_quota_expiration(client, monkeypatch):
    clock = [10000.0]

    monkeypatch.setattr(
        quota_module,
        "time",
        SimpleNamespace(monotonic=lambda: clock[0]),
    )

    for user_id in range(1, 11):
        for _ in range(30):
            enterprise_ai_quota.check(user_id)

    assert client.post(
        "/chat", headers=headers(11)
    ).status_code == 429

    clock[0] += 86400

    assert client.post(
        "/chat", headers=headers(11)
    ).status_code == 200

    assert len(enterprise_ai_quota.global_requests) == 1
