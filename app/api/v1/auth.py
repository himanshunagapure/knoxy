
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.postgres import get_db
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
    RefreshTokenResponse,
)
from app.core.auth_cookies import (
    clear_refresh_cookie,
    require_trusted_origin,
    set_refresh_cookie,
)
from app.core.config import settings
from app.services.auth_service import (
    EmailAlreadyRegistered,
    InvalidCredentials,
    InvalidRefreshToken,
    RefreshTokenReuse,
    SessionStoreUnavailable,
    login_user,
    logout_user,
    refresh_user_session,
    register_user,
)

from app.api.dependencies import get_current_user

router = APIRouter()


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    request: RegisterRequest,
    db: Session = Depends(get_db),
):
    try:
        return register_user(
            db=db,
            email=str(request.email),
            password=request.password,
        )

    except EmailAlreadyRegistered:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered.",
        )


def _invalid_session_response() -> JSONResponse:
    # Returned (not raised) so that the Set-Cookie header is kept.
    response = JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={"detail": "Invalid refresh token. Please log in again."},
    )
    clear_refresh_cookie(response)
    return response


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(require_trusted_origin)],
)
def login(
    request: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    try:
        result = login_user(
            db=db,
            email=str(request.email),
            password=request.password,
        )

    except InvalidCredentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    except SessionStoreUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is temporarily unavailable.",
        )

    set_refresh_cookie(response, result["refresh_token"])
    # response_model drops refresh_token from the JSON body.
    return result


@router.post(
    "/refresh",
    response_model=RefreshTokenResponse,
    dependencies=[Depends(require_trusted_origin)],
)
def refresh(
    request: Request,
    response: Response,
):
    refresh_token = request.cookies.get(settings.refresh_cookie_name)

    if not refresh_token:
        return _invalid_session_response()

    try:
        result = refresh_user_session(refresh_token)

    except (InvalidRefreshToken, RefreshTokenReuse):
        return _invalid_session_response()

    except SessionStoreUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is temporarily unavailable.",
        )

    set_refresh_cookie(response, result["refresh_token"])
    return result


# Revokes the whole token family and removes the cookie. Safe to call twice.
# If Redis is down, the cookie is kept and 503 returned, so logout can be retried.
@router.post("/logout", dependencies=[Depends(require_trusted_origin)])
def logout(
    request: Request,
    response: Response,
):
    refresh_token = request.cookies.get(settings.refresh_cookie_name)

    if refresh_token:
        try:
            logout_user(refresh_token)

        except InvalidRefreshToken:
            pass  # Nothing left to revoke; still remove the cookie.

        except SessionStoreUnavailable:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication service is temporarily unavailable.",
            )

    clear_refresh_cookie(response)
    return {"message": "Logged out successfully."}


#It returns the information of the currently authenticated user.
@router.get("/me", response_model=UserResponse)
def get_me(
    current_user=Depends(get_current_user),
):
    return current_user