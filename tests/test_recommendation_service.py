"""Unit tests for the LLM recommendation engine, prompt generator, retries, and fallback."""
import json
import pytest

from src.llm.client import MockLLMClient
from src.llm.prompts import build_recommendation_prompt, load_prompt_template
from src.models.preferences import UserPreferences
from src.models.restaurant import Restaurant
from src.services.filter_service import FilterResult
from src.services.recommendation_service import RecommendationService


@pytest.fixture
def sample_preferences():
    return UserPreferences(
        location="Indiranagar",
        budget="medium",
        cuisine="Italian",
        min_rating=4.0,
        additional_preferences="Quiet ambiance and good craft beers",
        top_n=3,
    )


@pytest.fixture
def sample_candidates():
    return [
        Restaurant(
            id="blr_1",
            name="Toit Brewpub & Kitchen",
            location="Indiranagar",
            cuisines=["Italian", "Continental", "Brewery"],
            rating=4.6,
            cost_for_two=1200,
            budget_band="medium",
            votes=1450,
        ),
        Restaurant(
            id="blr_2",
            name="Pasta Bistro Bellandur",
            location="Bellandur",
            cuisines=["Italian", "Desserts"],
            rating=4.4,
            cost_for_two=1400,
            budget_band="medium",
            votes=320,
        ),
        Restaurant(
            id="blr_3",
            name="Chianti Whitefield",
            location="Whitefield",
            cuisines=["Italian", "Fine Dining"],
            rating=4.3,
            cost_for_two=1500,
            budget_band="medium",
            votes=580,
        ),
        Restaurant(
            id="blr_4",
            name="Little Italy Koramangala",
            location="Koramangala 5Th Block",
            cuisines=["Italian", "Pizza"],
            rating=4.1,
            cost_for_two=1100,
            budget_band="medium",
            votes=420,
        ),
    ]


class TestPrompts:
    def test_load_prompt_template_success(self):
        system_tmpl, user_tmpl = load_prompt_template()
        assert "Zomato-inspired restaurant recommendation expert" in system_tmpl
        assert "User Preferences:" in user_tmpl
        assert "Candidate Restaurants (in JSON array format):" in user_tmpl

    def test_build_recommendation_prompt(self, sample_preferences, sample_candidates):
        messages = build_recommendation_prompt(sample_preferences, sample_candidates)
        assert len(messages) == 2
        assert messages[0]["role"] == "system"
        assert messages[1]["role"] == "user"

        user_content = messages[1]["content"]
        assert "Indiranagar" in user_content
        assert "medium" in user_content
        assert "Italian" in user_content
        assert "Quiet ambiance and good craft beers" in user_content
        assert "Toit Brewpub & Kitchen" in user_content
        assert "blr_1" in user_content


class TestRecommendationService:
    def test_recommend_with_mock_client(self, sample_preferences, sample_candidates):
        mock_client = MockLLMClient()
        service = RecommendationService(llm_client=mock_client)

        response = service.recommend(sample_preferences, sample_candidates)
        assert response.query == sample_preferences
        assert response.summary is not None
        assert len(response.recommendations) == 3  # clamped to top_n=3
        assert response.meta["llm_provider"] == "mock"
        assert response.meta["fallback_used"] is False
        assert response.meta["candidates_considered"] == 4

        for rec in response.recommendations:
            assert rec.explanation != ""
            assert rec.restaurant.id in ["blr_1", "blr_2", "blr_3", "blr_4"]

    def test_recommend_with_filter_result(self, sample_preferences, sample_candidates):
        filter_result = FilterResult(
            candidates=sample_candidates,
            total_before_cap=4,
            filters_relaxed=True,
            relaxation_details=["Dropped cuisine filter"],
        )
        mock_client = MockLLMClient()
        service = RecommendationService(llm_client=mock_client)

        response = service.recommend(sample_preferences, filter_result)
        assert response.meta["filters_relaxed"] is True
        assert response.meta["relaxation_details"] == ["Dropped cuisine filter"]
        assert len(response.recommendations) == 3

    def test_retry_on_first_failure(self, sample_preferences, sample_candidates):
        mock_client = MockLLMClient(fail_times=1, failure_exception=ValueError("Simulated network glitch"))
        service = RecommendationService(llm_client=mock_client)

        response = service.recommend(sample_preferences, sample_candidates)
        assert mock_client.call_count == 2
        assert response.meta["fallback_used"] is False
        assert len(response.recommendations) == 3

    def test_deterministic_fallback_when_retry_fails(self, sample_preferences, sample_candidates):
        mock_client = MockLLMClient(should_fail=True, failure_exception=RuntimeError("API persistent outage"))
        service = RecommendationService(llm_client=mock_client)

        response = service.recommend(sample_preferences, sample_candidates)
        assert response.meta["fallback_used"] is True
        assert response.meta["llm_provider"] == "fallback"
        assert len(response.recommendations) == 3

        recs = response.recommendations
        assert recs[0].restaurant.id == "blr_1"
        assert recs[0].rank == 1
        assert "aggregate rating of 4.6" in recs[0].explanation
        assert recs[1].restaurant.id == "blr_2"
        assert recs[2].restaurant.id == "blr_3"

    def test_empty_candidates(self, sample_preferences):
        service = RecommendationService(llm_client=MockLLMClient())
        response = service.recommend(sample_preferences, [])
        assert len(response.recommendations) == 0
        assert "No matching restaurants found" in response.summary
        assert response.meta["candidates_considered"] == 0
