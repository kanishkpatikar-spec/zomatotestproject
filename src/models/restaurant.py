"""Restaurant domain model — represents a single restaurant record.

See architecture.md §8.2 for the canonical specification.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class Restaurant(BaseModel):
    """A restaurant record from the processed dataset.

    All fields except optional ones are guaranteed to be populated
    after the ETL pipeline has run (Phase 1).
    """

    id: str = Field(..., description="Stable unique identifier")
    name: str = Field(..., description="Restaurant name")
    location: str = Field(..., description="City or locality")
    cuisines: list[str] = Field(
        default_factory=list,
        description="One or more cuisine tags",
    )
    rating: float = Field(..., ge=0.0, le=5.0, description="Aggregate rating (0–5)")
    cost_for_two: int = Field(..., ge=0, description="Estimated cost for two people (INR)")
    budget_band: str = Field(..., description="Budget band: low, medium, or high")
    address: str | None = Field(default=None, description="Full address")
    votes: int | None = Field(default=None, description="Review count / popularity signal")
    online_order: bool | None = Field(default=None, description="Delivery availability")
    book_table: bool | None = Field(default=None, description="Table booking available")
    rest_type: str | None = Field(default=None, description="Restaurant type (e.g., Casual Dining)")

    def to_candidate_dict(self) -> dict:
        """Serialise to a compact dict suitable for LLM prompt context.

        Only includes fields the LLM needs for ranking and explanation.
        """
        return {
            "id": self.id,
            "name": self.name,
            "location": self.location,
            "cuisines": self.cuisines,
            "rating": self.rating,
            "cost_for_two": self.cost_for_two,
            "budget_band": self.budget_band,
            "votes": self.votes,
        }
