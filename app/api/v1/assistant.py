from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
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
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return ask_organization_assistant(
            db=db,
            org_id=org_id,
            current_user=current_user,
            question=payload.question,
        )

    except (
        OrganizationAccessDenied,
        OrganizationPermissionDenied,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        )

    except LLMConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )

    except (LLMGenerationError, RerankerError, AssistantError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The knowledge assistant is temporarily unavailable.",
        )