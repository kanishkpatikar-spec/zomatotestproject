"""Recommendation service — orchestrates LLM ranking, parsing, and fallback logic."""
from __future__ import annotations

import logging
import time
from typing import Any

from src.llm.client import GroqClient, LLMClient
from src.llm.parser import parse_llm_response
from src.llm.prompts import build_recommendation_prompt
from src.models.preferences import UserPreferences
from src.models.recommendation import Recommendation, RecommendationResponse
from src.models.restaurant import Restaurant
from src.services.filter_service import FilterResult

logger = logging.getLogger(__name__)


class RecommendationService:
    """Service responsible for ranking candidate restaurants via Groq or fallback logic.

    Parameters
    ----------
    llm_client:
        Optional client interface for LLM completion. Defaults to production GroqClient.
    """

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client or GroqClient()

    def recommend(
        self,
        preferences: UserPreferences,
        candidates: list[Restaurant] | FilterResult,
    ) -> RecommendationResponse:
        """Rank candidates using the LLM and return structured recommendations.

        Includes automatic single retry on LLM/parser failure, followed by a
        deterministic fallback ranking based on rating if retry fails.
        """
        start_time = time.perf_counter()

        if isinstance(candidates, FilterResult):
            candidate_list = candidates.candidates
            filters_relaxed = candidates.filters_relaxed
            relaxation_details = candidates.relaxation_details
        else:
            candidate_list = list(candidates)
            filters_relaxed = False
            relaxation_details = []

        if not candidate_list:
            logger.warning("No candidates supplied to RecommendationService; returning empty response.")
            elapsed = round((time.perf_counter() - start_time) * 1000, 2)
            return RecommendationResponse(
                query=preferences,
                summary="No matching restaurants found for your preferences.",
                recommendations=[],
                meta={
                    "llm_provider": getattr(self.llm_client, "provider_name", "groq"),
                    "llm_model": getattr(self.llm_client, "model_name", "unknown"),
                    "candidates_considered": 0,
                    "latency_ms": elapsed,
                    "fallback_used": False,
                    "filters_relaxed": filters_relaxed,
                    "relaxation_details": relaxation_details,
                },
            )

        valid_ids = [r.id for r in candidate_list]
        id_to_restaurant = {r.id: r for r in candidate_list}
        fallback_used = False
        parsed_output: dict[str, Any] | None = None

        messages = build_recommendation_prompt(preferences, candidate_list)

        try:
            raw_text = self.llm_client.complete(messages)
            parsed_output = parse_llm_response(raw_text, valid_ids, top_n=preferences.top_n)
        except Exception as initial_error:
            logger.warning(
                "Initial LLM attempt failed (%s). Attempting one retry...", initial_error
            )
            try:
                raw_text = self.llm_client.complete(messages)
                parsed_output = parse_llm_response(raw_text, valid_ids, top_n=preferences.top_n)
            except Exception as retry_error:
                logger.error(
                    "LLM retry failed (%s). Using deterministic fallback ranking.", retry_error
                )
                fallback_used = True
                parsed_output = self._deterministic_fallback(preferences, candidate_list)

        recommendation_models: list[Recommendation] = []
        for item in parsed_output.get("recommendations", []):
            rest_id = item["restaurant_id"]
            restaurant = id_to_restaurant.get(rest_id)
            if not restaurant:
                continue
            recommendation_models.append(
                Recommendation(
                    rank=item["rank"],
                    restaurant=restaurant,
                    explanation=item["explanation"],
                    highlights=item.get("highlights", []),
                )
            )

        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        meta = {
            "llm_provider": "fallback" if fallback_used else getattr(self.llm_client, "provider_name", "groq"),
            "llm_model": getattr(self.llm_client, "model_name", "unknown"),
            "candidates_considered": len(candidate_list),
            "latency_ms": elapsed_ms,
            "fallback_used": fallback_used,
            "filters_relaxed": filters_relaxed,
            "relaxation_details": relaxation_details,
        }

        logger.info(
            "Recommendation complete — generated %d picks in %.1f ms (fallback=%s)",
            len(recommendation_models),
            elapsed_ms,
            fallback_used,
        )

        return RecommendationResponse(
            query=preferences,
            summary=parsed_output.get("summary"),
            recommendations=recommendation_models,
            meta=meta,
        )

    def _deterministic_fallback(
        self,
        preferences: UserPreferences,
        candidate_list: list[Restaurant],
    ) -> dict[str, Any]:
        """Generate deterministic ranking and template explanations when LLM fails."""
        logger.info("Executing rating-based deterministic fallback.")
        # Candidates from FilterService are already sorted by rating desc, then votes desc
        top_candidates = candidate_list[: preferences.top_n]
        recs = []
        for idx, rest in enumerate(top_candidates, start=1):
            cuisines_str = ", ".join(rest.cuisines) if rest.cuisines else "various cuisine"
            recs.append(
                {
                    "restaurant_id": rest.id,
                    "rank": idx,
                    "explanation": (
                        f"Recommended based on its excellent aggregate rating of {rest.rating}★ "
                        f"and pricing of ₹{rest.cost_for_two} for two in {rest.location}, "
                        f"matching your {preferences.budget} budget preference for {cuisines_str}."
                    ),
                    "highlights": [
                        f"{rest.rating}★ Rated",
                        f"{rest.budget_band.capitalize()} Budget",
                        *(rest.cuisines[:2] if rest.cuisines else []),
                    ],
                }
            )
        summary = (
            f"Here are the top {len(recs)} dining recommendations in {preferences.location} matching your "
            f"criteria, ranked by rating and popularity."
        )
        return {"summary": summary, "recommendations": recs}
