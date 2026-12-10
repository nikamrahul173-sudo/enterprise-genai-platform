
import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from backend.app.services.cloud_user_db import get_user_by_id


ALGORITHM = "HS256"
TOKEN_EXPIRY_MINUTES = 60
ISSUER = "enterprise-it-copilot"
AUDIENCE = "enterprise-it-users"

bearer_scheme = HTTPBearer(auto_error=False)


def get_secret_key():
    secret = os.getenv("JWT_SECRET_KEY", "")

    if len(secret.encode("utf-8")) < 32:
        raise HTTPException(
            status_code=503,
            detail="Authentication is not configured.",
        )

    return secret


def hash_password(password):
    encoded = password.encode("utf-8")

    if len(password) < 8 or len(encoded) > 72:
        raise ValueError("Invalid password length.")

    return bcrypt.hashpw(
        encoded,
        bcrypt.gensalt(rounds=12),
    ).decode("utf-8")


def verify_password(password, password_hash):
    try:
        return bcrypt.checkpw(
            password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except (ValueError, TypeError):
        return False


def create_access_token(user):
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user["id"]),
        "iat": now,
        "exp": now + timedelta(
            minutes=TOKEN_EXPIRY_MINUTES
        ),
        "iss": ISSUER,
        "aud": AUDIENCE,
    }

    return jwt.encode(
        payload,
        get_secret_key(),
        algorithm=ALGORITHM,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(
        bearer_scheme
    ),
):
    unauthorized = HTTPException(
        status_code=401,
        detail="Invalid or expired access token.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    try:
        payload = jwt.decode(
            credentials.credentials,
            get_secret_key(),
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={
                "require": [
                    "sub", "iat", "exp", "iss", "aud"
                ]
            },
        )

        user_id = int(payload["sub"])

    except (jwt.InvalidTokenError, ValueError, KeyError):
        raise unauthorized

    user = get_user_by_id(user_id)

    if not user or not user["is_active"]:
        raise unauthorized

    return user


def require_admin(user=Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Administrator access required.",
        )

    return user
