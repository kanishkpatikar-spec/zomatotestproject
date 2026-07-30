"""User preference model — captures all inputs for restaurant filtering and LLM ranking.

See architecture.md §8.1 for the canonical specification.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class UserPreferences(BaseModel):
    """Validated user preferences for restaurant recommendations.

    Attributes
    ----------
    location:
        Required city or locality name (case-insensitive matching).
    budget:
        Required budget band — one of ``low``, ``medium``, ``high``.
    cuisine:
        Optional cuisine filter (substring match in the cuisine list).
    min_rating:
        Minimum aggregate rating (0–5). Defaults to 0 (no filter).
    additional_preferences:
        Free-text preferences passed only to the LLM, not used for hard filtering.
        Clamped to 500 characters per architecture.md §15.3.
    top_n:
        Number of recommendations to return (1–10). Defaults to 5.
    """

    location: str = Field(
        ...,
        min_length=1,
        description="City or locality name",
    )
    budget: Literal["low", "medium", "high"] = Field(
        ...,
        description="Budget band: low, medium, or high",
    )
    cuisine: str | None = Field(
        default=None,
        description="Optional cuisine preference",
    )
    min_rating: float = Field(
        default=0.0,
        ge=0.0,
        le=5.0,
        description="Minimum rating threshold (0–5)",
    )
    additional_preferences: str | None = Field(
        default=None,
        description="Free-text preferences for the LLM",
    )
    top_n: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Number of recommendations to return",
    )

    # ── Validators ──────────────────────────────────────────────────────

    @field_validator("location", mode="before")
    @classmethod
    def normalize_location(cls, v: str) -> str:
        """Strip whitespace from location."""
        return v.strip() if isinstance(v, str) else v

    @field_validator("cuisine", mode="before")
    @classmethod
    def normalize_cuisine(cls, v: str | None) -> str | None:
        """Strip whitespace and treat empty string as None."""
        if v is None:
            return None
        v = v.strip()
        return v if v else None

    @field_validator("additional_preferences", mode="before")
    @classmethod
    def clamp_additional_preferences(cls, v: str | None) -> str | None:
        """Trim and cap additional preferences at 500 characters."""
        if v is None:
            return None
        v = v.strip()
        if not v:
            return None
        return v[:500]

    @field_validator("min_rating", mode="before")
    @classmethod
    def clamp_rating(cls, v: float) -> float:
        """Ensure rating is within 0–5."""
        if isinstance(v, (int, float)):
            return max(0.0, min(5.0, float(v)))
        return v
