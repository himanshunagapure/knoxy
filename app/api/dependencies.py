# When someone calls a protected endpoint, FastAPI executes this dependency first.
# Authentication flow
# Client sends API request with Bearer token
        # |
        # v
# Extract JWT from Authorization header
        # |
        # v
# Validate signature, issuer, audience, expiry and token type
        # |
        # v
# Extract user ID from sub
        # |
        # v

# Fetch user from PostgreSQL
        # |
        # v
# Authenticated
# Return user to the API endpoint

import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from jwt.exceptions import InvalidTokenError

from app.core.postgres import get_db
from app.core.tokens import decode_token
from app.repositories.user_repository import get_user_by_id


security = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
):
    # 1. Check whether Authorization header exists
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 2. Extract JWT
    token = credentials.credentials

    # 3. Validate token and ensure it is an access token
    try:
        payload = decode_token(token, expected_type="access")
    except InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 4. Extract user ID from JWT
    try:
        user_id = uuid.UUID(payload["sub"])
    except (ValueError, TypeError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 5. Fetch user from PostgreSQL
    user = get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 6. Return authenticated user
    return user