"""Contract tests for the FastAPI API layer.

Uses httpx.AsyncClient with MockLLMClient so no live Groq API calls
or real Parquet files are needed.

See implementation-plan.md §4.7 and architecture.md §16 Testing Strategy.
"""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from src.llm.client import MockLLMClient
from src.models.restaurant import Restaurant


# ── Fixtures ────────────────────────────────────────────────────────────


class FakeRepository:
    """Minimal in-memory repository stub for API tests."""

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


def _make_test_restaurants() -> list[Restaurant]:
    """Create a small dataset for contract tests."""
    return [
        Restaurant(
            id="api_1",
            name="Trattoria Roma",
            location="Indiranagar",
            cuisines=["Italian", "Pizza"],
            rating=4.5,
            cost_for_two=1200,
            budget_band="medium",
            votes=600,
        ),
        Restaurant(
            id="api_2",
            name="Curry House",
            location="Indiranagar",
            cuisines=["North Indian", "Biryani"],
            rating=4.3,
            cost_for_two=800,
            budget_band="medium",
            votes=450,
        ),
        Restaurant(
            id="api_3",
            name="Wok Express",
            location="Indiranagar",
            cuisines=["Chinese", "Thai"],
            rating=4.1,
            cost_for_two=600,
            budget_band="low",
            votes=300,
        ),
        Restaurant(
            id="api_4",
            name="Sushi Station",
            location="Koramangala 5Th Block",
            cuisines=["Japanese", "Sushi"],
            rating=4.6,
            cost_for_two=2000,
            budget_band="high",
            votes=720,
        ),
    ]


def _create_test_app(orchestrator_instance=None):
    """Create a FastAPI test app with the given orchestrator on app.state."""
    from src.main import create_app
    from src.services.orchestrator import Orchestrator

    app = create_app()

    if orchestrator_instance is not None:
        app.state.orchestrator = orchestrator_instance
    else:
        restaurants = _make_test_restaurants()
        repo = FakeRepository(restaurants)
        mock_client = MockLLMClient()
        app.state.orchestrator = Orchestrator(
            repository=repo,
            llm_client=mock_client,
            max_candidates=20,
        )

    return app


@pytest.fixture
def test_app():
    """FastAPI test app with mock orchestrator."""
    return _create_test_app()


@pytest.fixture
def test_app_no_dataset():
    """FastAPI test app with orchestrator=None (simulates missing dataset)."""
    from src.main import create_app

    app = create_app()
    app.state.orchestrator = None
    return app


# ── Contract Tests ──────────────────────────────────────────────────────


class TestHealthEndpoint:
    """Tests for GET /api/health."""

    @pytest.mark.asyncio
    async def test_health_returns_ok(self, test_app):
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/health")

        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["dataset_loaded"] is True
        assert data["restaurant_count"] == 4
        assert "version" in data

    @pytest.mark.asyncio
    async def test_health_degraded_when_no_dataset(self, test_app_no_dataset):
        transport = ASGITransport(app=test_app_no_dataset)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/health")

        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "degraded"
        assert data["dataset_loaded"] is False
        assert data["restaurant_count"] == 0


class TestRecommendationsEndpoint:
    """Tests for POST /api/recommendations."""

    @pytest.mark.asyncio
    async def test_valid_request_returns_200(self, test_app):
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/recommendations",
                json={
                    "location": "Indiranagar",
                    "budget": "medium",
                    "min_rating": 4.0,
                    "top_n": 3,
                },
            )

        assert resp.status_code == 200
        data = resp.json()

        # Response shape
        assert "query" in data
        assert "summary" in data
        assert "recommendations" in data
        assert "meta" in data

        # Recommendations are populated
        assert len(data["recommendations"]) > 0

        # Each recommendation has required fields
        for rec in data["recommendations"]:
            assert "rank" in rec
            assert "restaurant" in rec
            assert "explanation" in rec
            rest = rec["restaurant"]
            assert "id" in rest
            assert "name" in rest
            assert "cuisines" in rest
            assert "rating" in rest
            assert "cost_for_two" in rest
            assert "budget_band" in rest

        # Meta has required fields
        meta = data["meta"]
        assert "llm_provider" in meta
        assert "llm_model" in meta
        assert "candidates_considered" in meta
        assert "latency_ms" in meta

    @pytest.mark.asyncio
    async def test_invalid_budget_returns_422(self, test_app):
        """FastAPI returns 422 for invalid enum values (Pydantic validation)."""
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/recommendations",
                json={
                    "location": "Indiranagar",
                    "budget": "super_expensive",
                    "min_rating": 4.0,
                },
            )

        assert resp.status_code == 422  # Pydantic validation error

    @pytest.mark.asyncio
    async def test_missing_location_returns_422(self, test_app):
        """Missing required field 'location' returns 422."""
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/recommendations",
                json={
                    "budget": "medium",
                },
            )

        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_no_matches_returns_404(self, test_app):
        """When no restaurants match the filters, API returns 404."""
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/recommendations",
                json={
                    "location": "NonexistentCity",
                    "budget": "medium",
                    "min_rating": 5.0,
                    "top_n": 3,
                },
            )

        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_dataset_not_loaded_returns_503(self, test_app_no_dataset):
        """When dataset is not loaded, API returns 503."""
        transport = ASGITransport(app=test_app_no_dataset)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/recommendations",
                json={
                    "location": "Indiranagar",
                    "budget": "medium",
                },
            )

        assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_cuisine_filter_works(self, test_app):
        """Cuisine filter restricts results to matching restaurants."""
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/recommendations",
                json={
                    "location": "Indiranagar",
                    "budget": "medium",
                    "cuisine": "Italian",
                    "min_rating": 0.0,
                    "top_n": 5,
                },
            )

        assert resp.status_code == 200
        data = resp.json()
        assert len(data["recommendations"]) > 0

    @pytest.mark.asyncio
    async def test_response_meta_structure(self, test_app):
        """Meta object in response has the documented structure."""
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/recommendations",
                json={
                    "location": "Indiranagar",
                    "budget": "medium",
                    "top_n": 3,
                },
            )

        assert resp.status_code == 200
        meta = resp.json()["meta"]
        assert isinstance(meta["latency_ms"], (int, float))
        assert isinstance(meta["candidates_considered"], int)
        assert isinstance(meta["llm_provider"], str)
        assert isinstance(meta["llm_model"], str)


class TestLocationsEndpoint:
    """Tests for GET /api/locations."""

    @pytest.mark.asyncio
    async def test_locations_returns_list(self, test_app):
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/locations")

        assert resp.status_code == 200
        locations = resp.json()
        assert isinstance(locations, list)
        assert len(locations) > 0
        assert "Indiranagar" in locations

    @pytest.mark.asyncio
    async def test_locations_503_when_no_dataset(self, test_app_no_dataset):
        transport = ASGITransport(app=test_app_no_dataset)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/locations")

        assert resp.status_code == 503


class TestCuisinesEndpoint:
    """Tests for GET /api/cuisines."""

    @pytest.mark.asyncio
    async def test_cuisines_returns_list(self, test_app):
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/cuisines")

        assert resp.status_code == 200
        cuisines = resp.json()
        assert isinstance(cuisines, list)
        assert len(cuisines) > 0
        assert "Italian" in cuisines

    @pytest.mark.asyncio
    async def test_cuisines_503_when_no_dataset(self, test_app_no_dataset):
        transport = ASGITransport(app=test_app_no_dataset)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/cuisines")

        assert resp.status_code == 503
