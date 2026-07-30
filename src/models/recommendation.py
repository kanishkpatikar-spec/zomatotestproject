"""Recommendation domain models — output shapes for the recommendation pipeline.

See architecture.md §8.3 and §8.4 for the canonical specification.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from src.models.preferences import UserPreferences
from src.models.restaurant import Restaurant


class Recommendation(BaseModel):
    """A single ranked recommendation with AI-generated explanation."""

    rank: int = Field(..., ge=1, description="Rank order (1 = best)")
    restaurant: Restaurant = Field(..., description="The recommended restaurant")
    explanation: str = Field(..., description="AI-generated explanation of why this fits")
    highlights: list[str] = Field(
        default_factory=list,
        description="Optional tags (e.g. 'family-friendly', 'quick service')",
    )


class RecommendationResponse(BaseModel):
    """Complete response from the recommendation pipeline.

    Wraps the original query, ranked recommendations, an optional summary,
    and pipeline metadata.
    """

    query: UserPreferences = Field(..., description="The original user preferences")
    summary: str | None = Field(
        default=None,
        description="AI-generated overview of the shortlist",
    )
    recommendations: list[Recommendation] = Field(
        default_factory=list,
        description="Ranked recommendations",
    )
    meta: dict = Field(
        default_factory=dict,
        description="Pipeline metadata (latency, model, candidate count, etc.)",
    )
