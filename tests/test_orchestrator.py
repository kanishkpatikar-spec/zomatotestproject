"""Unit tests for the Orchestrator service.

Tests the full pipeline (filter → recommend) using MockLLMClient
so no live Groq API calls are made.
"""

import pytest

from src.llm.client import MockLLMClient
from src.models.preferences import UserPreferences
from src.models.restaurant import Restaurant
from src.services.orchestrator import Orchestrator


# ── Fixtures ────────────────────────────────────────────────────────────


class FakeRepository:
    """Minimal in-memory repository stub for orchestrator tests.

    Avoids loading the real Parquet file — creates a small DataFrame
    with known test data.
    """

    def __init__(self, restaurants: list[Restaurant]) -> None:
        import pandas as pd

        self._restaurants = restaurants
        records = []
        for r in restaurants:
            records.append({
                "id": r.id,
                "name": r.name,
                "location": r.location,
                "cuisines": r.cuisines,
                "rating": r.rating,
                "cost_for_two": r.cost_for_two,
                "budget_band": r.budget_band,
                "address": r.address,
                "votes": r.votes,
                "online_order": r.online_order,
                "book_table": r.book_table,
                "rest_type": r.rest_type,
            })
        self._df = pd.DataFrame(records) if records else pd.DataFrame()
        self._count = len(restaurants)

    @property
    def dataframe(self):
        return self._df

    @property
    def count(self):
        return self._count

    def get_all(self):
        return list(self._restaurants)

    def get_by_id(self, restaurant_id: str):
        for r in self._restaurants:
            if r.id == restaurant_id:
                return r
        return None

    def get_locations(self):
        return sorted(set(r.location for r in self._restaurants))

    def get_cuisines(self):
        all_cuisines = set()
        for r in self._restaurants:
            all_cuisines.update(r.cuisines)
        return sorted(all_cuisines)

    @staticmethod
    def _row_to_model(row):
        import numpy as np

        cuisines = row.get("cuisines", [])
        if isinstance(cuisines, np.ndarray):
            cuisines = cuisines.tolist()
        return Restaurant(
            id=str(row["id"]),
            name=str(row["name"]),
            location=str(row["location"]),
            cuisines=cuisines if isinstance(cuisines, list) else [],
            rating=float(row["rating"]),
            cost_for_two=int(row["cost_for_two"]),
            budget_band=str(row["budget_band"]),
        )

    @classmethod
    def _rows_to_models(cls, df):
        return [cls._row_to_model(row) for _, row in df.iterrows()]


@pytest.fixture
def sample_restaurants():
    """A small set of restaurants covering multiple locations and budgets."""
    return [
        Restaurant(
            id="test_1",
            name="Pasta Palace",
            location="Indiranagar",
            cuisines=["Italian", "Continental"],
            rating=4.5,
            cost_for_two=1200,
            budget_band="medium",
            votes=500,
        ),
        Restaurant(
            id="test_2",
            name="Spice Route",
            location="Indiranagar",
            cuisines=["North Indian", "Mughlai"],
            rating=4.3,
            cost_for_two=800,
            budget_band="medium",
            votes=320,
        ),
        Restaurant(
            id="test_3",
            name="Dragon Wok",
            location="Indiranagar",
            cuisines=["Chinese", "Thai"],
            rating=4.1,
            cost_for_two=700,
            budget_band="low",
            votes=250,
        ),
        Restaurant(
            id="test_4",
            name="Burger Barn",
            location="Koramangala 5Th Block",
            cuisines=["American", "Fast Food"],
            rating=3.9,
            cost_for_two=500,
            budget_band="low",
            votes=180,
        ),
        Restaurant(
            id="test_5",
            name="Le Gourmet",
            location="Indiranagar",
            cuisines=["French", "Continental"],
            rating=4.7,
            cost_for_two=2500,
            budget_band="high",
            votes=850,
        ),
    ]


@pytest.fixture
def orchestrator(sample_restaurants):
    """Orchestrator with a fake repository and mock LLM client."""
    repo = FakeRepository(sample_restaurants)
    mock_client = MockLLMClient()
    return Orchestrator(
        repository=repo,
        llm_client=mock_client,
        max_candidates=20,
    )


@pytest.fixture
def failing_orchestrator(sample_restaurants):
    """Orchestrator with a mock LLM client that always fails (triggers fallback)."""
    repo = FakeRepository(sample_restaurants)
    mock_client = MockLLMClient(
        should_fail=True,
        failure_exception=RuntimeError("Simulated Groq outage"),
    )
    return Orchestrator(
        repository=repo,
        llm_client=mock_client,
        max_candidates=20,
    )


# ── Tests ───────────────────────────────────────────────────────────────


class TestOrchestrator:
    """Tests for the Orchestrator service."""

    def test_recommend_returns_results(self, orchestrator):
        """Pipeline produces recommendations for valid preferences."""
        prefs = UserPreferences(
            location="Indiranagar",
            budget="medium",
            min_rating=4.0,
            top_n=3,
        )
        response = orchestrator.recommend(prefs)

        assert response.query == prefs
        assert len(response.recommendations) > 0
        assert response.summary is not None
        assert "latency_ms" in response.meta
        assert "candidates_considered" in response.meta
        assert response.meta["candidates_considered"] > 0

    def test_meta_includes_required_fields(self, orchestrator):
        """Response meta contains all required metadata fields."""
        prefs = UserPreferences(
            location="Indiranagar",
            budget="medium",
            top_n=3,
        )
        response = orchestrator.recommend(prefs)

        required_keys = [
            "llm_provider",
            "llm_model",
            "candidates_considered",
            "latency_ms",
            "filter_latency_ms",
            "llm_latency_ms",
        ]
        for key in required_keys:
            assert key in response.meta, f"Missing meta key: {key}"

    def test_empty_results_for_nonexistent_location(self, orchestrator):
        """Pipeline returns empty response for a location not in the dataset."""
        prefs = UserPreferences(
            location="NonexistentCity",
            budget="medium",
            top_n=3,
        )
        response = orchestrator.recommend(prefs)

        assert len(response.recommendations) == 0
        assert response.meta["candidates_considered"] == 0
        assert "No matching" in response.summary

    def test_fallback_when_llm_fails(self, failing_orchestrator):
        """When the LLM fails, the pipeline falls back to deterministic ranking."""
        prefs = UserPreferences(
            location="Indiranagar",
            budget="medium",
            min_rating=4.0,
            top_n=3,
        )
        response = failing_orchestrator.recommend(prefs)

        assert response.meta["fallback_used"] is True
        assert len(response.recommendations) > 0
        # Fallback should rank by rating descending
        ratings = [r.restaurant.rating for r in response.recommendations]
        assert ratings == sorted(ratings, reverse=True)

    def test_cuisine_filter_applied(self, orchestrator):
        """Cuisine filter narrows candidates correctly."""
        prefs = UserPreferences(
            location="Indiranagar",
            budget="medium",
            cuisine="Italian",
            min_rating=0.0,
            top_n=3,
        )
        response = orchestrator.recommend(prefs)

        # Should find at least Pasta Palace (Italian, medium, Indiranagar)
        assert len(response.recommendations) > 0
        rest_ids = [r.restaurant.id for r in response.recommendations]
        assert "test_1" in rest_ids

    def test_response_shape(self, orchestrator):
        """Response has the correct domain model shape."""
        prefs = UserPreferences(
            location="Indiranagar",
            budget="medium",
            top_n=2,
        )
        response = orchestrator.recommend(prefs)

        for rec in response.recommendations:
            assert rec.rank >= 1
            assert rec.explanation != ""
            assert rec.restaurant.name != ""
            assert rec.restaurant.id != ""

    def test_pipeline_timing_is_tracked(self, orchestrator):
        """Latency values are positive and make sense."""
        prefs = UserPreferences(
            location="Indiranagar",
            budget="medium",
            top_n=3,
        )
        response = orchestrator.recommend(prefs)

        assert response.meta["latency_ms"] >= 0
        assert response.meta["filter_latency_ms"] >= 0
        assert response.meta["llm_latency_ms"] >= 0
        # Total should be >= sum of parts (roughly)
        assert response.meta["latency_ms"] >= response.meta["filter_latency_ms"]
