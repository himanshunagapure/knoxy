
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    Request,
)

from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.postgres import get_db

from app.models.user import User

from app.schemas.assistant import (
    AssistantAskRequest,
    AssistantAskResponse,
)

from app.services.authorization_service import (
    OrganizationAccessDenied,
    OrganizationPermissionDenied,
)

from app.services.ai.assistant_service import (
    AssistantError,
    ask_organization_assistant,
)

from app.services.ai.llm_service import (
    LLMConfigurationError,
    LLMGenerationError,
    LLMRateLimitError,
    LLMTimeoutError,
)

from app.services.ai.reranker_service import RerankerError


router = APIRouter()


@router.post(
    "/orgs/{org_id}/assistant/ask",
    response_model=AssistantAskResponse,
    summary="Ask the organization knowledge assistant",
    status_code=status.HTTP_200_OK,
)
def ask_assistant_endpoint(
    org_id: UUID,
    payload: AssistantAskRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return ask_organization_assistant(
            db=db,
            org_id=org_id,
            current_user=current_user,
            question=payload.question,
            use_graph=payload.use_graph,
            request_id=request.state.request_id,
        )

    except (
        OrganizationAccessDenied,
        OrganizationPermissionDenied,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except LLMConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The knowledge assistant is not configured correctly.",
        ) from exc

    except LLMRateLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="The AI service is busy. Please try again later.",
            headers={"Retry-After": "10"},
        ) from exc

    except LLMTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The AI service did not respond in time.",
        ) from exc

    except (
        LLMGenerationError,
        RerankerError,
        AssistantError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The knowledge assistant is temporarily unavailable.",
        ) from exc
