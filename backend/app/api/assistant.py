"""API routes for the Packo AI assistant (Feature 1: form extraction only)."""

from fastapi import APIRouter, Depends, HTTPException
from app.api.deps import get_current_user
from app.core.config import settings
from app.core.rate_limit import SlidingWindowRateLimiter
from app.models.user import User
from app.schemas.assistant import (
    AssistantStatusResponse,
    ExtractFormRequest,
    ExtractFormResponse,
)
from app.services.assistant_service import PRIVACY_NOTICE, extract_form_from_description
from app.services.gemma_client import GemmaClient, GemmaError

router = APIRouter(prefix="/api/assistant", tags=["AI Assistant"])

assistant_rate_limiter = SlidingWindowRateLimiter(
    max_requests=settings.AI_RATE_LIMIT_MAX,
    window_seconds=settings.AI_RATE_LIMIT_WINDOW_SECONDS,
)


def get_gemma_client() -> GemmaClient:
    return GemmaClient()


@router.get("/status", response_model=AssistantStatusResponse)
def get_assistant_status(
    current_user: User = Depends(get_current_user),
    gemma_client: GemmaClient = Depends(get_gemma_client),
):
    if gemma_client.is_configured:
        return AssistantStatusResponse(
            available=True,
            model=gemma_client.model,
            fallback_model=gemma_client.fallback_model or None,
            privacy_notice=PRIVACY_NOTICE,
            reason=None,
        )
    return AssistantStatusResponse(
        available=False,
        model=gemma_client.model,
        fallback_model=gemma_client.fallback_model or None,
        privacy_notice=PRIVACY_NOTICE,
        reason="GEMMA_API_KEY is not configured on the server. Manual form entry works normally.",
    )


@router.post("/extract-form", response_model=ExtractFormResponse)
async def extract_form_fields(
    payload: ExtractFormRequest,
    current_user: User = Depends(get_current_user),
    gemma_client: GemmaClient = Depends(get_gemma_client),
):
    assistant_rate_limiter.check(f"assistant:{current_user.id}")
    try:
        return await extract_form_from_description(payload.description, client=gemma_client)
    except GemmaError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
