"""Filter service — deterministic candidate narrowing before LLM ranking.

Implements the filter pipeline from architecture.md §4.3:
    Location → Min Rating → Budget Band → Cuisine → Sort → Cap

Includes progressive relaxation (§4.3 Design Decisions) when fewer than
``MIN_CANDIDATES`` results remain.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.config import settings
from src.data.repository import RestaurantRepository
from src.models.preferences import UserPreferences
from src.models.restaurant import Restaurant

logger = logging.getLogger(__name__)

# Minimum candidates before relaxation kicks in
MIN_CANDIDATES = 3

# Budget band adjacency for relaxation
_ADJACENT_BANDS: dict[str, list[str]] = {
    "low": ["medium"],
    "medium": ["low", "high"],
    "high": ["medium"],
}


@dataclass
class FilterResult:
    """Outcome of the filter pipeline, including relaxation metadata."""

    candidates: list[Restaurant]
    total_before_cap: int = 0
    filters_relaxed: bool = False
    relaxation_details: list[str] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.candidates)

    def __iter__(self):
        return iter(self.candidates)



class FilterService:
    """Deterministic restaurant filter that narrows candidates based on
    user preferences.

    Parameters
    ----------
    repository:
        The restaurant repository to filter over.
    max_candidates:
        Maximum number of candidates to return (default from config).
    """

    def __init__(
        self,
        repository: RestaurantRepository,
        max_candidates: int | None = None,
    ) -> None:
        self._repo = repository
        self._max_candidates = max_candidates or settings.max_candidates

    # ── Public API ──────────────────────────────────────────────────────

    def filter(self, prefs: UserPreferences) -> FilterResult:
        """Apply all filters and return a capped, sorted candidate list.

        Steps:
            1. Filter by location (case-insensitive, partial match)
            2. Filter by min_rating
            3. Filter by budget_band
            4. Filter by cuisine (optional, case-insensitive substring)
            5. Sort by rating desc, then votes desc
            6. Cap at max_candidates
            7. Relax if fewer than MIN_CANDIDATES

        Returns
        -------
        FilterResult
            Typed result with candidates and relaxation metadata.
        """
        start = time.perf_counter()
        df = self._repo.dataframe

        logger.info(
            "Filtering %d restaurants — location=%r, budget=%r, cuisine=%r, min_rating=%.1f",
            len(df),
            prefs.location,
            prefs.budget,
            prefs.cuisine,
            prefs.min_rating,
        )

        # ── Step 1: Location filter (case-insensitive, partial match) ──
        filtered = self._filter_location(df, prefs.location)
        logger.debug("After location filter: %d", len(filtered))

        # ── Step 2: Min rating filter ──
        filtered = self._filter_rating(filtered, prefs.min_rating)
        logger.debug("After rating filter: %d", len(filtered))

        # ── Step 3: Budget band filter ──
        filtered = self._filter_budget(filtered, prefs.budget)
        logger.debug("After budget filter: %d", len(filtered))

        # ── Step 4: Cuisine filter (optional) ──
        if prefs.cuisine:
            filtered = self._filter_cuisine(filtered, prefs.cuisine)
            logger.debug("After cuisine filter: %d", len(filtered))

        # ── Step 5: Sort by rating desc, votes desc (includes deduplication) ──
        filtered = self._sort(filtered)

        # ── Step 6 & 7: Check for relaxation, then cap ──
        relaxed = False
        relaxation_details: list[str] = []

        if len(filtered) < MIN_CANDIDATES:
            filtered, relaxed, relaxation_details = self._relax_and_retry(
                df, prefs, len(filtered)
            )

        total_before_cap = len(filtered)

        # ── Step 8: Cap results ──
        filtered = filtered.head(self._max_candidates)

        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "Filter complete — %d candidates (capped from %d) in %.1f ms%s",
            len(filtered),
            total_before_cap,
            elapsed_ms,
            " [RELAXED]" if relaxed else "",
        )

        candidates = RestaurantRepository._rows_to_models(filtered)
        return FilterResult(
            candidates=candidates,
            total_before_cap=total_before_cap,
            filters_relaxed=relaxed,
            relaxation_details=relaxation_details,
        )

    # ── Individual filter helpers ───────────────────────────────────────

    @staticmethod
    def _filter_location(df: pd.DataFrame, location: str) -> pd.DataFrame:
        """Case-insensitive partial match on location.
        
        Note: The dataset covers localities within Bangalore (e.g., Indiranagar,
        Bellandur, Whitefield, Koramangala). If the generic city name 'bangalore'
        or 'bengaluru' is passed, treat it as matching all localities.
        """
        location_lower = location.lower().strip()
        if location_lower in {"bangalore", "bengaluru", "bangalore city", "bengaluru city", "all"}:
            return df
        mask = df["location"].astype(str).str.lower().str.contains(
            location_lower, na=False, regex=False
        )
        return df[mask]

    @staticmethod
    def _filter_rating(df: pd.DataFrame, min_rating: float) -> pd.DataFrame:
        """Keep restaurants with rating >= min_rating."""
        if min_rating <= 0:
            return df
        return df[df["rating"] >= min_rating]

    @staticmethod
    def _filter_budget(df: pd.DataFrame, budget: str) -> pd.DataFrame:
        """Exact match on budget band."""
        return df[df["budget_band"].astype(str).str.lower() == budget.lower()]

    @staticmethod
    def _filter_cuisine(df: pd.DataFrame, cuisine: str) -> pd.DataFrame:
        """Case-insensitive substring match across the cuisines list.

        A restaurant matches if ANY of its cuisines contains the search string.
        """
        cuisine_lower = cuisine.lower().strip()

        def _matches(cuisines_val) -> bool:
            if isinstance(cuisines_val, (list, np.ndarray)):
                return any(cuisine_lower in str(c).lower() for c in cuisines_val)
            return cuisine_lower in str(cuisines_val).lower()

        mask = df["cuisines"].apply(_matches)
        return df[mask]

    @staticmethod
    def _sort(df: pd.DataFrame) -> pd.DataFrame:
        """Sort by rating descending, then votes descending, and deduplicate by name."""
        if df.empty:
            return df
        sort_cols = ["rating"]
        ascending = [False]
        if "votes" in df.columns:
            sort_cols.append("votes")
            ascending.append(False)
        sorted_df = df.sort_values(sort_cols, ascending=ascending)
        # Deduplicate by case-insensitive name, keeping the highest rated/voted
        return sorted_df.loc[sorted_df["name"].astype(str).str.lower().drop_duplicates().index]

    # ── Relaxation logic ────────────────────────────────────────────────

    def _relax_and_retry(
        self,
        full_df: pd.DataFrame,
        prefs: UserPreferences,
        strict_count: int,
    ) -> tuple[pd.DataFrame, bool, list[str]]:
        """Progressively relax filters when too few candidates remain.

        Relaxation strategy (ordered):
            1. Drop cuisine filter (if applied)
            2. Widen budget to adjacent bands
            3. Lower min_rating by 0.5

        Returns
        -------
        tuple:
            (relaxed_df, was_relaxed, relaxation_details)
        """
        logger.info(
            "Only %d candidates found — attempting relaxation (min=%d)",
            strict_count,
            MIN_CANDIDATES,
        )

        relaxation_details: list[str] = []
        df = full_df.copy()

        # Always apply location filter — never relax location
        df = self._filter_location(df, prefs.location)

        # ── Relaxation 1: Drop cuisine ──
        current_min_rating = prefs.min_rating
        current_budgets = [prefs.budget]

        if prefs.cuisine:
            relaxation_details.append(
                f"Dropped cuisine filter '{prefs.cuisine}'"
            )
            logger.info("Relaxation: dropping cuisine filter '%s'", prefs.cuisine)

        # Apply rating
        result = self._filter_rating(df, current_min_rating)

        # Apply budget
        result = result[
            result["budget_band"].astype(str).str.lower().isin(
                [b.lower() for b in current_budgets]
            )
        ]

        result = self._sort(result)
        if len(result) >= MIN_CANDIDATES:
            return result, True, relaxation_details

        # ── Relaxation 2: Widen budget ──
        adjacent = _ADJACENT_BANDS.get(prefs.budget, [])
        if adjacent:
            current_budgets.extend(adjacent)
            relaxation_details.append(
                f"Widened budget from '{prefs.budget}' to include {adjacent}"
            )
            logger.info("Relaxation: widening budget to %s", current_budgets)

            result = self._filter_rating(df, current_min_rating)
            result = result[
                result["budget_band"].astype(str).str.lower().isin(
                    [b.lower() for b in current_budgets]
                )
            ]

            result = self._sort(result)
            if len(result) >= MIN_CANDIDATES:
                return result, True, relaxation_details

        # ── Relaxation 3: Lower min_rating ──
        if current_min_rating > 0:
            lowered_rating = max(0.0, current_min_rating - 0.5)
            relaxation_details.append(
                f"Lowered min_rating from {current_min_rating} to {lowered_rating}"
            )
            logger.info(
                "Relaxation: lowering min_rating from %.1f to %.1f",
                current_min_rating,
                lowered_rating,
            )

            result = self._filter_rating(df, lowered_rating)
            result = result[
                result["budget_band"].astype(str).str.lower().isin(
                    [b.lower() for b in current_budgets]
                )
            ]

            result = self._sort(result)
            if len(result) >= MIN_CANDIDATES:
                return result, True, relaxation_details

        # ── Final: Return whatever we have (may be < MIN_CANDIDATES) ──
        return result, bool(relaxation_details), relaxation_details
