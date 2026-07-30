"""Orchestrator service — end-to-end recommendation pipeline.

Wires together:
    1. Input validation (via Pydantic on UserPreferences)
    2. Deterministic filtering (FilterService)
    3. LLM ranking + explanation (RecommendationService)
    4. Metadata attachment (latency, model, candidate count)

See architecture.md §9 Request Lifecycle and implementation-plan.md §4.1.
"""

from __future__ import annotations

import logging
import time

from src.config import settings
from src.data.repository import RestaurantRepository
from src.llm.client import GroqClient, LLMClient
from src.models.preferences import UserPreferences
from src.models.recommendation import RecommendationResponse
from src.services.filter_service import FilterService
from src.services.recommendation_service import RecommendationService

logger = logging.getLogger(__name__)


class Orchestrator:
    """End-to-end recommendation orchestrator.

    Pipeline: validate → filter → Groq → merge → attach meta.

    Parameters
    ----------
    repository:
        The restaurant repository (loaded Parquet).
    llm_client:
        Optional LLM client override (defaults to GroqClient).
    max_candidates:
        Maximum candidates to pass to the LLM (defaults from config).
    """

    def __init__(
        self,
        repository: RestaurantRepository,
        llm_client: LLMClient | None = None,
        max_candidates: int | None = None,
    ) -> None:
        self._repository = repository
        self._filter_service = FilterService(
            repository, max_candidates=max_candidates
        )
        self._recommendation_service = RecommendationService(
            llm_client=llm_client or GroqClient()
        )

    # ── Public API ──────────────────────────────────────────────────────

    def recommend(self, preferences: UserPreferences) -> RecommendationResponse:
        """Execute the full recommendation pipeline.

        Steps
        -----
        1. Filter candidates using deterministic filters (with relaxation).
        2. If no candidates remain after filtering, return an empty response.
        3. Rank and explain via the LLM (or fallback).
        4. Attach pipeline metadata to the response.

        Parameters
        ----------
        preferences:
            Validated user preferences.

        Returns
        -------
        RecommendationResponse
            Complete response with ranked recommendations, summary, and metadata.
        """
        pipeline_start = time.perf_counter()

        # ── Step 1: Filter ──────────────────────────────────────────────
        logger.info(
            "Orchestrator: starting pipeline for location=%r, budget=%r, cuisine=%r",
            preferences.location,
            preferences.budget,
            preferences.cuisine,
        )

        filter_start = time.perf_counter()
        filter_result = self._filter_service.filter(preferences)
        filter_ms = round((time.perf_counter() - filter_start) * 1000, 2)

        logger.info(
            "Orchestrator: filter returned %d candidates in %.1f ms (relaxed=%s)",
            len(filter_result),
            filter_ms,
            filter_result.filters_relaxed,
        )

        # ── Step 2: Check for empty results ─────────────────────────────
        if len(filter_result) == 0:
            elapsed = round((time.perf_counter() - pipeline_start) * 1000, 2)
            logger.warning("Orchestrator: no candidates after filtering.")
            return RecommendationResponse(
                query=preferences,
                summary="No matching restaurants found for your preferences. "
                "Try broadening your search — consider a different location, "
                "adjusting your budget, or removing the cuisine filter.",
                recommendations=[],
                meta={
                    "llm_provider": "none",
                    "llm_model": "none",
                    "candidates_considered": 0,
                    "latency_ms": elapsed,
                    "filter_latency_ms": filter_ms,
                    "fallback_used": False,
                    "filters_relaxed": filter_result.filters_relaxed,
                    "relaxation_details": filter_result.relaxation_details,
                },
            )

        # ── Step 3: LLM ranking ─────────────────────────────────────────
        llm_start = time.perf_counter()
        response = self._recommendation_service.recommend(
            preferences, filter_result
        )
        llm_ms = round((time.perf_counter() - llm_start) * 1000, 2)

        # ── Step 4: Enrich metadata ─────────────────────────────────────
        total_ms = round((time.perf_counter() - pipeline_start) * 1000, 2)
        response.meta["filter_latency_ms"] = filter_ms
        response.meta["llm_latency_ms"] = llm_ms
        response.meta["latency_ms"] = total_ms

        logger.info(
            "Orchestrator: pipeline complete — %d recommendations in %.1f ms",
            len(response.recommendations),
            total_ms,
        )

        return response

    # ── Accessors for API routes ────────────────────────────────────────

    @property
    def repository(self) -> RestaurantRepository:
        """Expose the repository for location/cuisine listing endpoints."""
        return self._repository
