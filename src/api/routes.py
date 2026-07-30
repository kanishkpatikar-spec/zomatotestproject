"""FastAPI route definitions for the restaurant recommendation API.

Endpoints:
    POST /api/recommendations  — Generate AI-powered recommendations
    GET  /api/health            — Service health and dataset status
    GET  /api/locations         — Distinct locations for UI autocomplete
    GET  /api/cuisines          — Distinct cuisines for UI dropdowns

See architecture.md §7 API Design and §7.2 Error Responses.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError

from src.api.schemas import (
    ErrorResponse,
    HealthResponse,
    RecommendationRequest,
    RecommendationResponseOut,
)
from src.models.preferences import UserPreferences

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["recommendations"])


# ── POST /api/recommendations ──────────────────────────────────────────


@router.post(
    "/recommendations",
    response_model=RecommendationResponseOut,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid input"},
        404: {"model": ErrorResponse, "description": "No matching restaurants"},
        502: {"model": ErrorResponse, "description": "LLM provider failure"},
        503: {"model": ErrorResponse, "description": "Dataset not loaded"},
    },
    summary="Generate restaurant recommendations",
    description="Accept user preferences and return AI-ranked restaurant recommendations.",
)
async def post_recommendations(
    body: RecommendationRequest,
    request: Request,
) -> dict[str, Any]:
    """Generate personalized restaurant recommendations.

    Pipeline: validate → filter → Groq LLM → merge → return.
    """
    orchestrator = request.app.state.orchestrator

    if orchestrator is None:
        raise HTTPException(
            status_code=503,
            detail="Service unavailable: dataset not loaded. Run ETL first.",
        )

    # Convert API DTO to domain model
    try:
        preferences = UserPreferences(
            location=body.location,
            budget=body.budget,
            cuisine=body.cuisine,
            min_rating=body.min_rating,
            additional_preferences=body.additional_preferences,
            top_n=body.top_n,
        )
    except ValidationError as e:
        logger.warning("Input validation failed: %s", e)
        raise HTTPException(
            status_code=400,
            detail=f"Invalid input: {e}",
        )

    # Execute pipeline
    try:
        response = orchestrator.recommend(preferences)
    except Exception as e:
        logger.error("Pipeline error: %s", e, exc_info=True)
        raise HTTPException(
            status_code=502,
            detail="Recommendation engine encountered an error. Please try again.",
        )

    # Return 404 if no recommendations were generated
    if len(response.recommendations) == 0:
        raise HTTPException(
            status_code=404,
            detail=response.summary
            or "No matching restaurants found for your preferences.",
        )

    # Serialize domain response to API contract
    return response.model_dump(mode="json")


# ── GET /api/health ────────────────────────────────────────────────────


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health check",
    description="Returns service status and whether the dataset is loaded.",
)
async def get_health(request: Request) -> HealthResponse:
    """Return health status including dataset load state."""
    from src import __version__

    orchestrator = request.app.state.orchestrator
    dataset_loaded = orchestrator is not None
    restaurant_count = 0

    if dataset_loaded:
        try:
            restaurant_count = orchestrator.repository.count
        except Exception:
            dataset_loaded = False

    return HealthResponse(
        status="ok" if dataset_loaded else "degraded",
        dataset_loaded=dataset_loaded,
        restaurant_count=restaurant_count,
        version=__version__,
    )


# ── GET /api/locations ─────────────────────────────────────────────────


@router.get(
    "/locations",
    response_model=list[str],
    summary="List available locations",
    description="Returns sorted distinct locations from the dataset for UI autocomplete.",
)
async def get_locations(request: Request) -> list[str]:
    """Return all unique locations in the dataset."""
    orchestrator = request.app.state.orchestrator

    if orchestrator is None:
        raise HTTPException(
            status_code=503,
            detail="Service unavailable: dataset not loaded.",
        )

    return orchestrator.repository.get_locations()


# ── GET /api/cuisines ──────────────────────────────────────────────────


@router.get(
    "/cuisines",
    response_model=list[str],
    summary="List available cuisines",
    description="Returns sorted distinct cuisines from the dataset for UI dropdowns.",
)
async def get_cuisines(request: Request) -> list[str]:
    """Return all unique cuisines across all restaurants."""
    orchestrator = request.app.state.orchestrator

    if orchestrator is None:
        raise HTTPException(
            status_code=503,
            detail="Service unavailable: dataset not loaded.",
        )

    return orchestrator.repository.get_cuisines()
