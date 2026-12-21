"""Refresh-token cookie handling and origin checking for auth endpoints."""

from fastapi import HTTPException, Request, Response, status

from app.core.config import settings

# The browser only attaches the cookie to the auth endpoints.
COOKIE_PATH = "/api/v1/auth"


def set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        path=COOKIE_PATH,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=COOKIE_PATH,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )


def require_trusted_origin(request: Request) -> None:
    """CSRF defence in addition to SameSite=Strict.

    Browsers send Origin on every POST. Requests without it come from
    non-browser clients, which cannot be tricked into sending a user's cookie.
    """
    origin = request.headers.get("origin")

    if origin is not None and origin not in settings.allowed_origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Origin not allowed.",
        )
