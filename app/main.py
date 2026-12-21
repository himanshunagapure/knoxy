from fastapi import FastAPI, HTTPException, Request
import uvicorn
from pydantic import BaseModel, EmailStr, Field
import time

from app.api.v1.health import router as health_router
from app.api.v1.auth import router as auth_router
from app.api.v1.organizations import router as organizations_router
from app.api.v1.memberships import router as memberships_router

from app.api.v1.documents import router as documents_router
from app.api.v1.document_metadata import router as document_metadata_router
from app.api.v1.search import router as search_router

from app.api.v1.assistant import router as assistant_router

from app.middleware.request_logging import request_logging_middleware

#Application factory pattern
def create_app() -> FastAPI:
    """Create and configure the Knoxy FastAPI application."""

    app = FastAPI(
        title="Knoxy API",
        description="Multi-tenant Knowledge Management API",
        version="1.0.0",
    )

    # Register API routers
    app.include_router(
        health_router,
        prefix="/api/v1",
        tags=["Health"],
    )

    app.include_router(
        auth_router,
        prefix="/api/v1/auth",
        tags=["Authentication"],
    )

    app.include_router(
        organizations_router,
        prefix="/api/v1",
        tags=["Organizations"],
    )

    app.include_router(
        memberships_router,
        prefix="/api/v1",
        tags=["Memberships"],
    )

    app.include_router(
        documents_router,
        prefix="/api/v1",
        tags=["Documents"],
    )


    app.include_router(
        document_metadata_router,
        prefix="/api/v1",
        tags=["Document Metadata"],
    )

    app.include_router(
        search_router,
        prefix="/api/v1",
        tags=["Search"],
    )

    app.include_router(
        assistant_router,
        prefix="/api/v1",
        tags=["Intelligent Knowledge Assistant"],
    )
    # Your responses will now include a header like: X-Request-ID: 6a77e7f8-...
    app.middleware("http")(request_logging_middleware)

    @app.get("/")
    def home():
        return {
            "message": "Welcome to Knoxy API"
        }

    return app


# Application instance
app = create_app()


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )

# class UserInfo(BaseModel):

#     name: str = Field(
#         min_length=3,
#         max_length=50
#     )

#     email: EmailStr
#     phone: str | None = None
#     age: int = Field(
#         ge=18,
#         le=60
#     )

# @app.middleware("http")
# async def log_requests(request:Request, call_next):
#     start_time = time.time()
#     print(f"Request received: {request.method} {request.url.path}")
#     response = await call_next(request)
#     end_time = time.time() - start_time
#     print(f"Respose completed in {end_time} seconds")
#     return response

# users: dict[str, UserInfo] = {}
# @app.post("/user/register")
# def register_user(user: UserInfo):
#     if user.email in users:
#         raise HTTPException(status_code=400, detail="Email already registered")
#     users[user.email] = user
#     return(user)

# @app.get("/user/{user_email}")
# def get_user(user_email: EmailStr):
#     if user_email not in users:
#         raise HTTPException(status_code=404, detail="User not found")
#     return users[user_email]

# if __name__ == "__main__":
#     uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)