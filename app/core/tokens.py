
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from jwt.exceptions import InvalidTokenError

from app.core.config import settings


def _validate_secret() -> None:
    if len(settings.jwt_secret_key) < 32:
        raise RuntimeError(
            "JWT_SECRET_KEY must be configured with at least 32 characters."
        )


def create_token(
    user_id: str,
    token_type: str,
    expires_delta: timedelta,
    family_id: str | None = None,
) -> str:
    _validate_secret()

    now = datetime.now(timezone.utc)

    payload = {
        "sub": user_id,
        "type": token_type,
        "jti": str(uuid4()),
        "iat": now,
        "nbf": now,
        "exp": now + expires_delta,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }

    if family_id is not None:
        payload["family_id"] = family_id

    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def create_access_token(user_id: str) -> str:
    return create_token(
        user_id=user_id,
        token_type="access",
        expires_delta=timedelta(
            minutes=settings.access_token_expire_minutes
        ),
    )


def create_refresh_token(
    user_id: str,
    family_id: str,
) -> str:
    return create_token(
        user_id=user_id,
        token_type="refresh",
        expires_delta=timedelta(
            days=settings.refresh_token_expire_days
        ),
        family_id=family_id,
    )


def decode_token(token: str, expected_type: str) -> dict:
    _validate_secret()

    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        options={
            "require": [
                "sub",
                "type",
                "jti",
                "iat",
                "nbf",
                "exp",
                "iss",
                "aud",
            ]
        },
    )

    if payload.get("type") != expected_type:
        raise InvalidTokenError("Invalid token type.")

    return payload
