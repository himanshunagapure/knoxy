
from uuid import uuid4

from redis.exceptions import RedisError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from jwt.exceptions import InvalidTokenError

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.core.tokens import (
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.core.refresh_sessions import (
    register_refresh_session,
    rotate_refresh_session,
    revoke_refresh_family,
)
from app.repositories.user_repository import (
    create_user,
    get_user_by_email,
)


class EmailAlreadyRegistered(Exception):
    pass


class InvalidCredentials(Exception):
    pass


class InvalidRefreshToken(Exception):
    pass


class RefreshTokenReuse(Exception):
    pass


class SessionStoreUnavailable(Exception):
    pass


def _refresh_ttl() -> int:
    return settings.refresh_token_expire_days * 24 * 60 * 60


def register_user(
    db: Session,
    email: str,
    password: str,
):
    normalized_email = email.strip().lower()

    existing_user = get_user_by_email(db, normalized_email)

    if existing_user:
        raise EmailAlreadyRegistered

    hashed_password = hash_password(password)

    try:
        user = create_user(
            db=db,
            email=normalized_email,
            hashed_password=hashed_password,
        )
        db.commit()
        db.refresh(user)
        return user

    except IntegrityError:
        db.rollback()
        raise EmailAlreadyRegistered

def login_user(
    db: Session,
    email: str,
    password: str,
) -> dict:
    normalized_email = email.strip().lower()

    user = get_user_by_email(db, normalized_email)

    if (
        user is None
        or user.hashed_password is None
        or not verify_password(password, user.hashed_password)
    ):
        raise InvalidCredentials

    family_id = str(uuid4())

    access_token = create_access_token(str(user.id))
    #Login: Creates a token family and registers its first refresh token in Redis.
    refresh_token = create_refresh_token(
        str(user.id),
        family_id,
    )

    refresh_payload = decode_token(refresh_token, "refresh")

    try:
        register_refresh_session(
            user_id=str(user.id),
            jti=refresh_payload["jti"],
            family_id=family_id,
            ttl_seconds=_refresh_ttl(),
        )
    except RedisError as exc:
        raise SessionStoreUnavailable from exc

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
        "user": user,
    }


def refresh_user_session(refresh_token: str) -> dict:
    try:
        payload = decode_token(refresh_token, "refresh")
    except InvalidTokenError as exc:
        raise InvalidRefreshToken from exc

    user_id = payload.get("sub")
    old_jti = payload.get("jti")
    family_id = payload.get("family_id")

    if not user_id or not old_jti or not family_id:
        raise InvalidRefreshToken

    new_refresh_token = create_refresh_token(
        user_id,
        family_id,
    )
    new_payload = decode_token(new_refresh_token, "refresh")

    try:
        result = rotate_refresh_session(
            user_id=user_id,
            old_jti=old_jti,
            new_jti=new_payload["jti"],
            family_id=family_id,
            ttl_seconds=_refresh_ttl(),
        )
    except RedisError as exc:
        raise SessionStoreUnavailable from exc

    if result == 0:
        raise RefreshTokenReuse

    if result != 1:
        raise InvalidRefreshToken

    return {
        "access_token": create_access_token(user_id),
        "refresh_token": new_refresh_token,
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
    }

# Revokes all refresh tokens in the same family.
def logout_user(refresh_token: str) -> None:
    try:
        payload = decode_token(refresh_token, "refresh")
    except InvalidTokenError as exc:
        raise InvalidRefreshToken from exc

    user_id = payload.get("sub")
    jti = payload.get("jti")
    family_id = payload.get("family_id")

    if not user_id or not jti or not family_id:
        raise InvalidRefreshToken

    try:
        revoked = revoke_refresh_family(
            user_id=user_id,
            jti=jti,
            family_id=family_id,
        )
    except RedisError as exc:
        raise SessionStoreUnavailable from exc
    if not revoked:
        raise InvalidRefreshToken