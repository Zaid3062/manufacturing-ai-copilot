"""Liveness endpoint: independent of future database/LLM dependencies."""

from fastapi import APIRouter

from app.models.schemas import HealthResponse

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Confirm that the web service itself is accepting requests."""
    return HealthResponse(status="ok")
