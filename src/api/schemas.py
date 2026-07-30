"""API request/response schemas — Pydantic DTOs for FastAPI.

These are thin wrappers that decouple the HTTP contract from the internal
domain models.  FastAPI uses these for automatic validation, serialization,
and OpenAPI doc generation.

See architecture.md §7 API Design and §8 Data Models.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


# ── Request Schemas ─────────────────────────────────────────────────────


class RecommendationRequest(BaseModel):
    """POST /api/recommendations request body.

    Mirrors UserPreferences but lives in the API layer so the HTTP contract
    can evolve independently of the domain model.
    """

    location: str = Field(
        ...,
        min_length=1,
        description="City or locality name (e.g., 'Bangalore', 'Indiranagar')",
        examples=["Bangalore"],
    )
    budget: Literal["low", "medium", "high"] = Field(
        ...,
        description="Budget band",
        examples=["medium"],
    )
    cuisine: str | None = Field(
        default=None,
        description="Optional cuisine preference (e.g., 'Italian', 'North Indian')",
        examples=["Chinese"],
    )
    min_rating: float = Field(
        default=0.0,
        ge=0.0,
        le=5.0,
        description="Minimum aggregate rating (0–5)",
        examples=[4.0],
    )
    additional_preferences: str | None = Field(
        default=None,
        description="Free-text preferences for the AI (max 500 chars)",
        examples=["family-friendly, quick service"],
    )
    top_n: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Number of recommendations to return (1–10)",
        examples=[5],
    )


# ── Response Schemas ────────────────────────────────────────────────────


class RestaurantOut(BaseModel):
    """Restaurant data exposed in the API response."""

    id: str
    name: str
    location: str
    cuisines: list[str]
    rating: float
    cost_for_two: int
    budget_band: str
    address: str | None = None
    votes: int | None = None
    online_order: bool | None = None
    book_table: bool | None = None
    rest_type: str | None = None


class RecommendationOut(BaseModel):
    """A single recommendation in the API response."""

    rank: int
    restaurant: RestaurantOut
    explanation: str
    highlights: list[str] = Field(default_factory=list)


class RecommendationResponseOut(BaseModel):
    """Full response from POST /api/recommendations."""

    query: RecommendationRequest
    summary: str | None = None
    recommendations: list[RecommendationOut] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)


class HealthResponse(BaseModel):
    """Response from GET /api/health."""

    status: str = Field(..., description="Service status: 'ok' or 'degraded'")
    dataset_loaded: bool = Field(..., description="Whether the dataset is loaded")
    restaurant_count: int = Field(
        ..., description="Number of restaurants in the dataset"
    )
    version: str = Field(..., description="Application version")


class ErrorResponse(BaseModel):
    """Standard error response body."""

    detail: str = Field(..., description="Human-readable error description")
    error_code: str | None = Field(
        default=None, description="Machine-readable error code"
    )
    suggestions: list[str] = Field(
        default_factory=list,
        description="Actionable suggestions to resolve the error",
    )
