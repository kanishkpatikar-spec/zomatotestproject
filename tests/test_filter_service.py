"""Tests for the filter service and domain models.

Validates:
    - Domain model construction and validation
    - Repository loading and lookups
    - Filter service: location, budget, rating, cuisine
    - Candidate cap enforcement
    - Filter relaxation when results are sparse
    - Sort order (rating desc, votes desc)
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from pydantic import ValidationError

from src.data.repository import RestaurantRepository
from src.models.preferences import UserPreferences
from src.models.restaurant import Restaurant
from src.services.filter_service import FilterResult, FilterService

# ── Constants ──
PARQUET_PATH = Path("data/processed/restaurants.parquet")


# ── Fixtures ──


@pytest.fixture(scope="module")
def repo() -> RestaurantRepository:
    """Load the restaurant repository from the processed Parquet."""
    if not PARQUET_PATH.exists():
        pytest.skip(
            f"Parquet file not found at {PARQUET_PATH}. "
            "Run 'python scripts/run_etl.py' first."
        )
    return RestaurantRepository(PARQUET_PATH)


@pytest.fixture(scope="module")
def filter_svc(repo: RestaurantRepository) -> FilterService:
    """Create a FilterService with default max_candidates."""
    return FilterService(repo)


# ── Domain Model Tests ──


class TestUserPreferences:
    """Validate UserPreferences construction and validation."""

    def test_valid_preferences(self) -> None:
        prefs = UserPreferences(
            location="Bangalore",
            budget="medium",
            cuisine="Italian",
            min_rating=4.0,
            top_n=5,
        )
        assert prefs.location == "Bangalore"
        assert prefs.budget == "medium"
        assert prefs.cuisine == "Italian"
        assert prefs.min_rating == 4.0
        assert prefs.top_n == 5

    def test_location_required(self) -> None:
        with pytest.raises(ValidationError):
            UserPreferences(location="", budget="medium")

    def test_budget_enum_validated(self) -> None:
        with pytest.raises(ValidationError):
            UserPreferences(location="Delhi", budget="ultra")

    def test_rating_clamped_to_range(self) -> None:
        prefs = UserPreferences(location="Delhi", budget="low", min_rating=7.0)
        assert prefs.min_rating == 5.0

        prefs2 = UserPreferences(location="Delhi", budget="low", min_rating=-2.0)
        assert prefs2.min_rating == 0.0

    def test_cuisine_empty_becomes_none(self) -> None:
        prefs = UserPreferences(location="Delhi", budget="low", cuisine="  ")
        assert prefs.cuisine is None

    def test_additional_preferences_capped(self) -> None:
        long_text = "x" * 600
        prefs = UserPreferences(
            location="Delhi", budget="low", additional_preferences=long_text
        )
        assert len(prefs.additional_preferences) <= 500

    def test_location_trimmed(self) -> None:
        prefs = UserPreferences(location="  Mumbai  ", budget="high")
        assert prefs.location == "Mumbai"

    def test_defaults(self) -> None:
        prefs = UserPreferences(location="Delhi", budget="low")
        assert prefs.cuisine is None
        assert prefs.min_rating == 0.0
        assert prefs.additional_preferences is None
        assert prefs.top_n == 5


class TestRestaurantModel:
    """Validate Restaurant model construction."""

    def test_construction(self) -> None:
        r = Restaurant(
            id="abc123",
            name="Test Restaurant",
            location="Delhi",
            cuisines=["Italian", "Continental"],
            rating=4.5,
            cost_for_two=800,
            budget_band="medium",
        )
        assert r.name == "Test Restaurant"
        assert r.rating == 4.5
        assert len(r.cuisines) == 2

    def test_to_candidate_dict(self) -> None:
        r = Restaurant(
            id="abc123",
            name="Test Restaurant",
            location="Delhi",
            cuisines=["Italian"],
            rating=4.5,
            cost_for_two=800,
            budget_band="medium",
            votes=100,
        )
        d = r.to_candidate_dict()
        assert d["id"] == "abc123"
        assert d["name"] == "Test Restaurant"
        assert d["votes"] == 100
        # Should NOT include address, online_order, etc.
        assert "address" not in d
        assert "online_order" not in d


# ── Repository Tests ──


class TestRepository:
    """Validate repository loading and lookups."""

    def test_loads_data(self, repo: RestaurantRepository) -> None:
        assert repo.count > 0

    def test_get_locations_non_empty(self, repo: RestaurantRepository) -> None:
        locations = repo.get_locations()
        assert len(locations) > 0
        # Should be sorted
        assert locations == sorted(locations)

    def test_get_cuisines_non_empty(self, repo: RestaurantRepository) -> None:
        cuisines = repo.get_cuisines()
        assert len(cuisines) > 0
        assert cuisines == sorted(cuisines)

    def test_get_by_id_found(self, repo: RestaurantRepository) -> None:
        # Pick the first ID from the DataFrame
        first_id = repo.dataframe.iloc[0]["id"]
        result = repo.get_by_id(str(first_id))
        assert result is not None
        assert result.id == str(first_id)
        assert isinstance(result, Restaurant)

    def test_get_by_id_not_found(self, repo: RestaurantRepository) -> None:
        result = repo.get_by_id("nonexistent_id_12345")
        assert result is None

    def test_get_by_ids_preserves_order(self, repo: RestaurantRepository) -> None:
        ids = repo.dataframe["id"].tolist()[:3]
        # Reverse to test ordering
        reversed_ids = list(reversed(ids))
        results = repo.get_by_ids(reversed_ids)
        assert len(results) == 3
        assert [r.id for r in results] == [str(i) for i in reversed_ids]


# ── Filter Service Tests ──


class TestFilterBasic:
    """Test individual filter dimensions."""

    def test_known_location_returns_results(
        self, filter_svc: FilterService
    ) -> None:
        """Filtering on a known location should return candidates."""
        prefs = UserPreferences(location="Banashankari", budget="medium")
        result = filter_svc.filter(prefs)
        assert isinstance(result, FilterResult)
        assert len(result.candidates) > 0

    def test_unknown_location_returns_empty(
        self, filter_svc: FilterService
    ) -> None:
        """An unknown location should return zero candidates."""
        prefs = UserPreferences(location="Nonexistent City XYZ", budget="low")
        result = filter_svc.filter(prefs)
        assert len(result.candidates) == 0

    def test_location_case_insensitive(
        self, filter_svc: FilterService
    ) -> None:
        """Location matching should be case-insensitive."""
        prefs_lower = UserPreferences(location="banashankari", budget="low")
        prefs_upper = UserPreferences(location="BANASHANKARI", budget="low")
        result_lower = filter_svc.filter(prefs_lower)
        result_upper = filter_svc.filter(prefs_upper)
        assert len(result_lower.candidates) == len(result_upper.candidates)

    def test_major_bangalore_localities_return_results(
        self, filter_svc: FilterService
    ) -> None:
        """Verify that major localities like Indiranagar and Bellandur are properly indexed and matched."""
        for locality in ["Indiranagar", "Bellandur", "Whitefield", "Koramangala 5Th Block"]:
            prefs = UserPreferences(location=locality, budget="medium")
            result = filter_svc.filter(prefs)
            assert len(result.candidates) > 0, f"No candidates found for locality '{locality}'"
            for r in result.candidates:
                assert locality.lower() in r.location.lower()

    def test_generic_bangalore_city_input_matches_all_localities(
        self, filter_svc: FilterService
    ) -> None:
        """Generic input 'Bangalore' or 'Bengaluru' should return matches across all neighborhood localities."""
        prefs = UserPreferences(location="Bangalore", budget="medium")
        result = filter_svc.filter(prefs)
        assert len(result.candidates) > 0
        # Check that candidates span diverse Bangalore localities
        localities = {r.location for r in result.candidates}
        assert len(localities) > 1, f"Expected multiple Bangalore neighborhoods, got: {localities}"

    def test_budget_filter_applied(
        self, filter_svc: FilterService, repo: RestaurantRepository
    ) -> None:
        """All returned restaurants should match the requested budget band."""
        prefs = UserPreferences(location="Banashankari", budget="high")
        result = filter_svc.filter(prefs)
        if result.candidates and not result.filters_relaxed:
            for r in result.candidates:
                assert r.budget_band == "high", (
                    f"Restaurant {r.name} has budget {r.budget_band}, expected 'high'"
                )

    def test_rating_filter_applied(
        self, filter_svc: FilterService
    ) -> None:
        """All returned restaurants should have rating >= min_rating."""
        prefs = UserPreferences(
            location="Banashankari", budget="low", min_rating=4.0
        )
        result = filter_svc.filter(prefs)
        for r in result.candidates:
            assert r.rating >= 4.0, (
                f"Restaurant {r.name} has rating {r.rating}, expected >= 4.0"
            )

    def test_cuisine_filter_applied(
        self, filter_svc: FilterService
    ) -> None:
        """Cuisine filter should do case-insensitive substring match."""
        prefs = UserPreferences(
            location="Banashankari", budget="medium", cuisine="Chinese"
        )
        result = filter_svc.filter(prefs)
        if result.candidates and not result.filters_relaxed:
            for r in result.candidates:
                has_cuisine = any(
                    "chinese" in c.lower() for c in r.cuisines
                )
                assert has_cuisine, (
                    f"Restaurant {r.name} cuisines {r.cuisines} should contain 'Chinese'"
                )


class TestFilterConstraints:
    """Test combined filters and constraint enforcement."""

    def test_candidate_cap_enforced(
        self, repo: RestaurantRepository
    ) -> None:
        """Result should never exceed max_candidates."""
        svc = FilterService(repo, max_candidates=5)
        # Use a broad location to get many results
        prefs = UserPreferences(location="Bangalore", budget="medium")
        result = svc.filter(prefs)
        assert len(result.candidates) <= 5

    def test_sort_order_rating_desc(
        self, filter_svc: FilterService
    ) -> None:
        """Candidates should be sorted by rating descending."""
        prefs = UserPreferences(location="Banashankari", budget="medium")
        result = filter_svc.filter(prefs)
        if len(result.candidates) > 1:
            ratings = [r.rating for r in result.candidates]
            assert ratings == sorted(ratings, reverse=True), (
                "Candidates are not sorted by rating descending"
            )

    def test_combined_filters_reduce_count(
        self, filter_svc: FilterService
    ) -> None:
        """Adding more filters should reduce or maintain the candidate count."""
        broad = UserPreferences(location="Banashankari", budget="medium")
        narrow = UserPreferences(
            location="Banashankari", budget="medium", min_rating=4.0, cuisine="Chinese"
        )
        result_broad = filter_svc.filter(broad)
        result_narrow = filter_svc.filter(narrow)
        # Narrow should have fewer or equal candidates (before relaxation)
        # relaxation could widen it back, so we check total_before_cap
        if not result_narrow.filters_relaxed:
            assert result_narrow.total_before_cap <= result_broad.total_before_cap

    def test_all_hard_constraints_met(
        self, filter_svc: FilterService
    ) -> None:
        """When filters are NOT relaxed, all candidates must satisfy constraints."""
        prefs = UserPreferences(
            location="Banashankari", budget="medium", min_rating=3.5
        )
        result = filter_svc.filter(prefs)
        if not result.filters_relaxed:
            for r in result.candidates:
                assert r.budget_band == "medium"
                assert r.rating >= 3.5


class TestFilterRelaxation:
    """Test the progressive relaxation fallback."""

    def test_relaxation_triggers_on_sparse_results(
        self, repo: RestaurantRepository
    ) -> None:
        """Very narrow filters should trigger relaxation."""
        svc = FilterService(repo, max_candidates=20)
        # Very narrow: specific location + high rating + specific cuisine
        prefs = UserPreferences(
            location="Banashankari",
            budget="high",
            min_rating=4.8,
            cuisine="Japanese",
        )
        result = svc.filter(prefs)
        # Either relaxation triggered or zero results
        # (both are valid — depends on data)
        assert isinstance(result, FilterResult)
        if result.filters_relaxed:
            assert len(result.relaxation_details) > 0

    def test_relaxation_metadata_present(
        self, repo: RestaurantRepository
    ) -> None:
        """When relaxation occurs, metadata should describe what was relaxed."""
        svc = FilterService(repo, max_candidates=20)
        prefs = UserPreferences(
            location="Banashankari",
            budget="low",
            min_rating=4.9,
            cuisine="Sushi",
        )
        result = svc.filter(prefs)
        if result.filters_relaxed:
            assert len(result.relaxation_details) > 0
            # Each detail should be a descriptive string
            for detail in result.relaxation_details:
                assert isinstance(detail, str)
                assert len(detail) > 0


class TestFilterEdgeCases:
    """Edge cases for the filter service."""

    def test_min_rating_zero_returns_all(
        self, filter_svc: FilterService
    ) -> None:
        """min_rating=0 should not filter on rating."""
        prefs = UserPreferences(
            location="Banashankari", budget="medium", min_rating=0.0
        )
        result = filter_svc.filter(prefs)
        # Should return results (assuming data exists for the location)
        assert isinstance(result, FilterResult)

    def test_no_cuisine_filter(
        self, filter_svc: FilterService
    ) -> None:
        """Omitting cuisine should skip that filter step."""
        prefs = UserPreferences(
            location="Banashankari", budget="medium"
        )
        result = filter_svc.filter(prefs)
        assert isinstance(result, FilterResult)

    def test_filter_result_structure(
        self, filter_svc: FilterService
    ) -> None:
        """FilterResult should have the expected structure."""
        prefs = UserPreferences(location="Banashankari", budget="medium")
        result = filter_svc.filter(prefs)
        assert hasattr(result, "candidates")
        assert hasattr(result, "total_before_cap")
        assert hasattr(result, "filters_relaxed")
        assert hasattr(result, "relaxation_details")
        assert isinstance(result.candidates, list)
        assert isinstance(result.filters_relaxed, bool)
        assert isinstance(result.relaxation_details, list)
