import os
import hmac
import re
import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.app.services.cloud_user_db import (
    create_user,
    DuplicateUserError,
    get_user_by_email,
)

from backend.app.services.cloud_auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    get_secret_key,
)


from backend.app.services.cloud_permissions import (
    require_enterprise_mode,
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
    dependencies=[Depends(require_enterprise_mode)],
)


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=72)
    registration_code: str = Field(
        default="", max_length=256
    )


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=72)


def public_user(user):
    return {
        "id": user["id"],
        "full_name": user["full_name"],
        "email": user["email"],
        "role": user["role"],
        "is_active": bool(user["is_active"]),
        "created_at": user["created_at"],
    }


@router.post("/register", status_code=201)
def register(request: RegisterRequest):
    get_secret_key()

    expected_code = os.getenv(
        "EMPLOYEE_REGISTRATION_CODE", ""
    )

    if not expected_code:
        raise HTTPException(
            status_code=503,
            detail="Employee registration is not configured.",
        )

    if not hmac.compare_digest(
        request.registration_code.encode("utf-8"),
        expected_code.encode("utf-8"),
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid employee registration code.",
        )

    email = request.email.strip().lower()
    full_name = request.full_name.strip()

    if len(full_name) < 2:
        raise HTTPException(
            status_code=422,
            detail="Enter a valid full name.",
        )

    if not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+", email
    ):
        raise HTTPException(
            status_code=422,
            detail="Enter a valid email address.",
        )

    try:
        password_hash = hash_password(request.password)
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Password must contain at least 8 characters and not exceed 72 bytes.",
        )

    try:
        user = create_user(
            full_name=full_name,
            email=email,
            password_hash=password_hash,
        )
    except DuplicateUserError:
        raise HTTPException(
            status_code=409,
            detail="Email is already registered.",
        )

    return {
        "message": "Employee registered successfully.",
        "user": public_user(user),
    }


@router.post("/login")
def login(request: LoginRequest):
    get_secret_key()

    user = get_user_by_email(request.email)

    if (
        not user
        or not user["is_active"]
        or not verify_password(
            request.password,
            user["password_hash"],
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
        )

    return {
        "access_token": create_access_token(user),
        "token_type": "bearer",
        "expires_in": 3600,
        "user": public_user(user),
    }


@router.get("/me")
def current_user(user=Depends(get_current_user)):
    return public_user(user)



from backend.app.services.cloud_auth import require_admin


@router.get("/admin/check")
def admin_check(user=Depends(require_admin)):
    return {
        "message": "Administrator access granted.",
        "user": public_user(user),
    }
