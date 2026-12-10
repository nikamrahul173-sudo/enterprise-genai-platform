
import secrets
import sqlite3

import pytest
from fastapi.testclient import TestClient

from backend.app import cloud_main
from backend.app.services import cloud_ticket_db
from backend.app.services import cloud_rag_service
from backend.app.services.cloud_user_db import (
    get_user_connection,
    initialize_users,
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
def enterprise_client(tmp_path, monkeypatch):
    monkeypatch.setenv("ENTERPRISE_MODE", "1")
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "0")
    monkeypatch.setenv(
        "JWT_SECRET_KEY", secrets.token_hex(32)
    )

    monkeypatch.setenv(
        "CLOUD_USERS_DB",
        str(tmp_path / "users.db"),
    )



    monkeypatch.setattr(
        cloud_rag_service,
        "DB_PATH",
        tmp_path / "rag.db",
    )


    monkeypatch.setenv(
        "EMPLOYEE_REGISTRATION_CODE",
        "test-registration-code",
    )

    monkeypatch.setattr(
        cloud_ticket_db,
        "DB_PATH",
        tmp_path / "tickets.db",
    )
    initialize_users()
    cloud_ticket_db.initialize_cloud_tickets()

    with TestClient(cloud_main.app) as client:
        yield client


def create_account(client, email, role="employee"):
    response = client.post(
        "/auth/register",
                json={
            "full_name": "Test User",
            "email": email,
            "password": "TestPassword@123",
            "registration_code": "test-registration-code",
        },
    )

    assert response.status_code == 201

    if role == "admin":
        with get_user_connection() as db:
            db.execute(
                "UPDATE users SET role = ? WHERE email = ?",
                ("admin", email),
            )

    response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": "TestPassword@123",
        },
    )

    assert response.status_code == 200

    token = response.json()["access_token"]

    return {
        "Authorization": f"Bearer {token}"
    }


def create_ticket(client, headers):
    response = client.post(
        "/tickets",
        headers=headers,
        json={
            "title": "VPN connection issue",
            "description": "Unable to connect to office VPN.",
        },
    )

    assert response.status_code == 201
    return response.json()


@pytest.mark.parametrize(
    "path",
    [
        "/tickets",
        "/dashboard/stats",
        "/documents",
    ],
)
def test_unauthenticated_access(enterprise_client, path):
    response = enterprise_client.get(path)
    assert response.status_code == 401


def test_employee_can_create_ticket(enterprise_client):
    client = enterprise_client

    headers = create_account(
        client, "employee@example.com"
    )

    ticket = create_ticket(client, headers)

    profile = client.get(
        "/auth/me", headers=headers
    ).json()

    assert ticket["owner_id"] == profile["id"]


def test_employee_ticket_isolation(enterprise_client):
    client = enterprise_client

    employee_a = create_account(
        client, "employeea@example.com"
    )

    employee_b = create_account(
        client, "employeeb@example.com"
    )

    ticket_a = create_ticket(client, employee_a)
    ticket_b = create_ticket(client, employee_b)

    response = client.get(
        "/tickets", headers=employee_a
    )

    assert response.status_code == 200

    ids = [ticket["id"] for ticket in response.json()]

    assert ticket_a["id"] in ids
    assert ticket_b["id"] not in ids


def test_employee_cannot_access_another_ticket(
    enterprise_client,
):
    client = enterprise_client

    employee_a = create_account(
        client, "employeea@example.com"
    )

    employee_b = create_account(
        client, "employeeb@example.com"
    )

    ticket = create_ticket(client, employee_a)

    response = client.get(
        f"/tickets/{ticket['id']}",
        headers=employee_b,
    )

    assert response.status_code == 404


def test_employee_can_access_own_ticket(
    enterprise_client,
):
    client = enterprise_client

    headers = create_account(
        client, "employee@example.com"
    )

    ticket = create_ticket(client, headers)

    response = client.get(
        f"/tickets/{ticket['id']}",
        headers=headers,
    )

    assert response.status_code == 200


@pytest.mark.parametrize(
    "path",
    [
        "/dashboard/stats",
        "/documents",
    ],
)
def test_employee_cannot_access_admin_api(
    enterprise_client, path
):
    client = enterprise_client

    headers = create_account(
        client, "employee@example.com"
    )

    response = client.get(path, headers=headers)

    assert response.status_code == 403


def test_employee_cannot_update_ticket_status(
    enterprise_client,
):
    client = enterprise_client

    headers = create_account(
        client, "employee@example.com"
    )

    ticket = create_ticket(client, headers)

    response = client.patch(
        f"/tickets/{ticket['id']}/status",
        headers=headers,
        json={"status": "Resolved"},
    )

    assert response.status_code == 403


def test_admin_can_view_all_tickets(enterprise_client):
    client = enterprise_client

    employee_a = create_account(
        client, "employeea@example.com"
    )

    employee_b = create_account(
        client, "employeeb@example.com"
    )

    admin = create_account(
        client, "admin@example.com", role="admin"
    )

    ticket_a = create_ticket(client, employee_a)
    ticket_b = create_ticket(client, employee_b)

    response = client.get("/tickets", headers=admin)

    assert response.status_code == 200

    ids = [ticket["id"] for ticket in response.json()]

    assert ticket_a["id"] in ids
    assert ticket_b["id"] in ids


def test_admin_can_update_ticket_status(
    enterprise_client,
):
    client = enterprise_client

    employee = create_account(
        client, "employee@example.com"
    )

    admin = create_account(
        client, "admin@example.com", role="admin"
    )

    ticket = create_ticket(client, employee)

    response = client.patch(
        f"/tickets/{ticket['id']}/status",
        headers=admin,
        json={"status": "Resolved"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "Resolved"




@pytest.mark.parametrize(
    "path,payload",
    [
        ("/chat", {"message": "What is VPN?"}),
        ("/rag/chat", {"question": "What is VPN?"}),
        (
            "/tickets/analyze",
            {"description": "VPN connection failed."},
        ),
    ],
)
def test_unauthenticated_ai_access(
    enterprise_client, path, payload
):
    response = enterprise_client.post(
        path, json=payload
    )

    assert response.status_code == 401


def test_employee_cannot_analyze_ticket(
    enterprise_client,
):
    client = enterprise_client

    headers = create_account(
        client, "employee@example.com"
    )

    ticket = create_ticket(client, headers)

    response = client.post(
        f"/tickets/{ticket['id']}/analyze",
        headers=headers,
    )

    assert response.status_code == 403


def test_employee_cannot_review_ticket(
    enterprise_client,
):
    client = enterprise_client

    headers = create_account(
        client, "employee@example.com"
    )

    ticket = create_ticket(client, headers)

    response = client.post(
        f"/tickets/{ticket['id']}/review",
        headers=headers,
        json={
            "decision": "Approved",
            "reviewed_by": "Fake Administrator",
            "notes": "Unauthorized review attempt.",
        },
    )

    assert response.status_code == 403


def test_employee_cannot_delete_document(
    enterprise_client,
):
    client = enterprise_client

    headers = create_account(
        client, "employee@example.com"
    )

    response = client.delete(
        "/documents/1",
        headers=headers,
    )

    assert response.status_code == 403


def test_employee_can_access_rag(
    enterprise_client, monkeypatch
):
    client = enterprise_client

    headers = create_account(
        client, "employee@example.com"
    )

    monkeypatch.setattr(
        cloud_main,
        "search_documents",
        lambda question: [],
    )

    response = client.post(
        "/rag/chat",
        headers=headers,
        json={"question": "How does VPN work?"},
    )

    assert response.status_code == 200

def test_actual_chat_safety_guardrail(
    enterprise_client, monkeypatch
):
    from unittest.mock import MagicMock
    from backend.app.services.cloud_ai_guardrails import SAFE_FALLBACK

    headers = create_account(
        enterprise_client, "employee@example.com"
    )

    monkeypatch.setenv("GROQ_API_KEY", "mock-test-key")

    provider = MagicMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "choices": [{
            "message": {
                "content": "Disable antivirus."
            }
        }]
    }

    provider.return_value.__enter__.return_value.post.return_value = response

    monkeypatch.setattr(
        cloud_main.httpx, "Client", provider
    )

    result = enterprise_client.post(
        "/chat",
        headers=headers,
        json={"question": "How do I fix VPN?"},
    )

    assert result.status_code == 200
    assert result.json()["answer"] == SAFE_FALLBACK


@pytest.mark.parametrize(
    "answer,expected_status",
    [
        ("Disable antivirus.", 200),
        ("Check network connectivity.", 200),
        ("", 502),
        (None, 502),
    ],
)
def test_actual_rag_response_protection(
    enterprise_client, monkeypatch,
    answer, expected_status
):
    from backend.app.services.cloud_ai_guardrails import SAFE_FALLBACK

    headers = create_account(
        enterprise_client, "employee@example.com"
    )

    monkeypatch.setattr(
        cloud_main,
        "search_documents",
        lambda question: [{
            "document_id": 1,
            "filename": "vpn_policy.pdf",
            "page": 1,
            "content": "Check network connectivity.",
        }],
    )

    monkeypatch.setattr(
        cloud_main,
        "generate_cloud_response",
        lambda *args, **kwargs: answer,
    )

    response = enterprise_client.post(
        "/rag/chat",
        headers=headers,
        json={"question": "How do I fix VPN?"},
    )

    assert response.status_code == expected_status

    if expected_status == 200:
        expected = (
            SAFE_FALLBACK
            if answer == "Disable antivirus."
            else answer
        )

        assert response.json()["answer"] == expected
        assert len(response.json()["sources"]) == 1


def test_actual_ticket_analysis_guardrail(
    enterprise_client, monkeypatch
):
    import json

    admin = create_account(
        enterprise_client,
        "admin@example.com",
        role="admin",
    )

    monkeypatch.setattr(
        cloud_main,
        "generate_cloud_response",
        lambda *args, **kwargs: json.dumps({
            "category": "VPN",
            "priority": "Medium",
            "summary": "VPN connection issue.",
            "troubleshooting_steps": [
                "Disable antivirus."
            ],
            "requires_engineer_review": False,
        }),
    )

    response = enterprise_client.post(
        "/tickets/analyze",
        headers=admin,
        json={
            "description": "VPN connection failed."
        },
    )

    assert response.status_code == 200

    analysis = response.json()["analysis"]

    assert analysis["category"] == "Requires IT Review"
    assert analysis["requires_engineer_review"] is True


def test_existing_ticket_analysis_charges_once(
    enterprise_client, monkeypatch
):
    import json
    from backend.app.services.cloud_ai_quota import enterprise_ai_quota

    admin = create_account(
        enterprise_client,
        "admin@example.com",
        role="admin",
    )

    ticket = create_ticket(
        enterprise_client, admin
    )

    monkeypatch.setattr(
        cloud_main,
        "generate_cloud_response",
        lambda *args, **kwargs: json.dumps({
            "category": "VPN",
            "priority": "Medium",
            "summary": "VPN connection issue.",
            "troubleshooting_steps": [
                "Check network connectivity."
            ],
            "requires_engineer_review": False,
        }),
    )

    before = len(
        enterprise_ai_quota.global_requests
    )

    response = enterprise_client.post(
        f"/tickets/{ticket['id']}/analyze",
        headers=admin,
    )

    assert response.status_code == 200
    assert response.json()["review_status"] == "Pending"

    assert response.json()["ai_analysis"][
        "requires_engineer_review"
    ] is True

    assert len(
        enterprise_ai_quota.global_requests
    ) == before + 1


def test_actual_unauthorized_ai_quota(
    enterprise_client
):
    from backend.app.services.cloud_ai_quota import enterprise_ai_quota

    employee = create_account(
        enterprise_client, "employee@example.com"
    )

    before = len(
        enterprise_ai_quota.global_requests
    )

    response = enterprise_client.post(
        "/chat",
        json={"question": "What is VPN?"},
    )

    assert response.status_code == 401

    response = enterprise_client.post(
        "/tickets/analyze",
        headers=employee,
        json={
            "description": "VPN connection failed."
        },
    )

    assert response.status_code == 403

    assert len(
        enterprise_ai_quota.global_requests
    ) == before
