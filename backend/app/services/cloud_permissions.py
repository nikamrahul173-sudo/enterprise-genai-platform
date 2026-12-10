
import os

from fastapi import Depends, HTTPException

from backend.app.services.cloud_auth import (
    get_current_user,
    bearer_scheme,
)


def enterprise_mode_enabled():
    return os.getenv("ENTERPRISE_MODE", "0") == "1"


def require_enterprise_mode():
    if not enterprise_mode_enabled():
        raise HTTPException(
            status_code=404,
            detail="Enterprise mode is not enabled.",
        )

    if os.getenv("PUBLIC_DEMO_MODE", "0") == "1":
        raise HTTPException(
            status_code=503,
            detail="Conflicting application modes.",
        )


def require_enterprise_user(
    mode=Depends(require_enterprise_mode),
    user=Depends(get_current_user),
):
    return user


def require_enterprise_admin(
    user=Depends(require_enterprise_user),
):
    if user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Administrator access required.",
        )

    return user


def require_api_user(
    credentials=Depends(bearer_scheme),
):
    if enterprise_mode_enabled():
        require_enterprise_mode()
        return get_current_user(credentials)

    if os.getenv("PUBLIC_DEMO_MODE", "0") == "1":
        return None

    raise HTTPException(
        status_code=503,
        detail="Application mode is not configured.",
    )


def require_api_admin(
    user=Depends(require_api_user),
):
    if user is not None and user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Administrator access required.",
        )

    return user
