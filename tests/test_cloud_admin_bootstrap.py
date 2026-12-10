import pytest

from backend.app.services.cloud_admin_bootstrap import (
    bootstrap_cloud_admin,
)
from backend.app.services.cloud_user_db import (
    get_user_by_email,
    create_user,
)
from backend.app.services.cloud_auth import (
    hash_password,
    verify_password,
)


@pytest.fixture
def bootstrap_config(tmp_path, monkeypatch):
    monkeypatch.setenv("ENTERPRISE_MODE", "1")
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "0")
    monkeypatch.setenv(
        "CLOUD_USERS_DB", str(tmp_path / "users.db")
    )
    monkeypatch.setenv(
        "BOOTSTRAP_ADMIN_NAME", "Test Administrator"
    )
    monkeypatch.setenv(
        "BOOTSTRAP_ADMIN_EMAIL", "admin@example.com"
    )
    monkeypatch.setenv(
        "BOOTSTRAP_ADMIN_PASSWORD", "SyntheticTestPassword123!"
    )


def test_bootstrap_creates_admin(bootstrap_config):
    bootstrap_cloud_admin()

    user = get_user_by_email("admin@example.com")

    assert user["role"] == "admin"
    assert verify_password(
        "SyntheticTestPassword123!", user["password_hash"]
    )


def test_bootstrap_is_idempotent(bootstrap_config):
    bootstrap_cloud_admin()
    first = get_user_by_email("admin@example.com")

    bootstrap_cloud_admin()
    second = get_user_by_email("admin@example.com")

    assert first == second


def test_bootstrap_does_not_reset_password(
    bootstrap_config, monkeypatch
):
    bootstrap_cloud_admin()
    first = get_user_by_email("admin@example.com")

    monkeypatch.setenv(
        "BOOTSTRAP_ADMIN_PASSWORD", "DifferentTestPassword123!"
    )

    bootstrap_cloud_admin()

    assert get_user_by_email("admin@example.com") == first


def test_bootstrap_does_not_promote_employee(bootstrap_config):
    create_user(
        "Test Employee",
        "admin@example.com",
        hash_password("EmployeeTest123!")
    )

    with pytest.raises(RuntimeError):
        bootstrap_cloud_admin()

    assert get_user_by_email("admin@example.com")["role"] == "employee"


def test_bootstrap_disabled_in_demo(
    bootstrap_config, monkeypatch
):
    monkeypatch.setenv("ENTERPRISE_MODE", "0")
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "1")

    bootstrap_cloud_admin()

    assert get_user_by_email("admin@example.com") is None


def test_bootstrap_rejects_incomplete_config(
    bootstrap_config, monkeypatch
):
    monkeypatch.delenv("BOOTSTRAP_ADMIN_PASSWORD")

    with pytest.raises(RuntimeError):
        bootstrap_cloud_admin()


def test_bootstrap_rejects_weak_password(
    bootstrap_config, monkeypatch
):
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", "short")

    with pytest.raises(RuntimeError):
        bootstrap_cloud_admin()


def test_bootstrap_without_configuration(
    bootstrap_config, monkeypatch
):
    for key in (
        "BOOTSTRAP_ADMIN_NAME",
        "BOOTSTRAP_ADMIN_EMAIL",
        "BOOTSTRAP_ADMIN_PASSWORD",
    ):
        monkeypatch.delenv(key)

    bootstrap_cloud_admin()

    assert get_user_by_email("admin@example.com") is None
