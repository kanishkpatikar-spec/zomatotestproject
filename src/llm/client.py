"""LLM client implementations for Groq and test mocks."""
from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from typing import Any

from src.config import settings

logger = logging.getLogger(__name__)


class LLMClient(ABC):
    """Abstract base class for LLM inference clients."""

    provider_name: str = "unknown"
    model_name: str = "unknown"

    @abstractmethod
    def complete(
        self,
        messages: list[dict[str, str]],
        response_format: dict[str, str] | None = None,
        temperature: float = 0.3,
    ) -> str:
        """Execute chat completion and return the text response."""
        pass


class GroqClient(LLMClient):
    """Production client wrapping the official Groq SDK."""

    provider_name = "groq"

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key or settings.groq_api_key
        self.model_name = model or settings.groq_model
        self.client: Any = None

        if self.api_key:
            try:
                from groq import Groq

                self.client = Groq(api_key=self.api_key)
            except Exception as e:
                logger.warning(f"Failed to initialize Groq SDK client: {e}")
        else:
            logger.warning("GroqClient initialized without a valid API key.")

    def complete(
        self,
        messages: list[dict[str, str]],
        response_format: dict[str, str] | None = None,
        temperature: float = 0.3,
    ) -> str:
        """Call Groq API to generate a chat completion response."""
        if not self.client:
            raise RuntimeError("GroqClient is not configured with a valid API key.")

        if response_format is None:
            response_format = {"type": "json_object"}

        try:
            logger.debug("Calling Groq model %s with %d messages.", self.model_name, len(messages))
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                response_format=response_format,
                temperature=temperature,
            )
            content = response.choices[0].message.content
            if content is None:
                raise ValueError("Groq API returned empty response content.")
            return content
        except Exception as e:
            logger.error("Groq API completion failed: %s", e)
            raise


class MockLLMClient(LLMClient):
    """Mock LLM client returning deterministic JSON for testing without Groq calls."""

    provider_name = "mock"

    def __init__(
        self,
        mock_response: str | dict[str, Any] | None = None,
        should_fail: bool = False,
        failure_exception: Exception | None = None,
        fail_times: int = 0,
        model: str = "mock-model-v1",
    ) -> None:
        self.mock_response = mock_response
        self.should_fail = should_fail
        self.failure_exception = failure_exception or RuntimeError("Mock LLM failure simulated")
        self.fail_times = fail_times
        self.model_name = model
        self.call_count = 0
        self.last_messages: list[dict[str, str]] = []

    def complete(
        self,
        messages: list[dict[str, str]],
        response_format: dict[str, str] | None = None,
        temperature: float = 0.3,
    ) -> str:
        """Return a pre-defined mock response or dynamically generate one from input messages."""
        self.call_count += 1
        self.last_messages = messages

        if self.should_fail or self.call_count <= self.fail_times:
            logger.warning("MockLLMClient simulating failure on call %d", self.call_count)
            raise self.failure_exception

        if self.mock_response is not None:
            if isinstance(self.mock_response, dict):
                return json.dumps(self.mock_response)
            return str(self.mock_response)

        # Automatically parse candidate JSON out of user prompt to create a valid response
        user_content = messages[-1]["content"] if messages else ""
        candidates_list = []
        try:
            marker = "Candidate Restaurants (in JSON array format):"
            if marker in user_content:
                json_part = user_content.split(marker)[1].strip()
                start_idx = json_part.find("[")
                end_idx = json_part.rfind("]")
                if start_idx != -1 and end_idx != -1:
                    candidates_list = json.loads(json_part[start_idx : end_idx + 1])
        except Exception as e:
            logger.debug("MockLLMClient could not auto-parse candidate JSON: %s", e)

        recs = []
        for idx, cand in enumerate(candidates_list[:5], start=1):
            recs.append(
                {
                    "restaurant_id": str(cand.get("id", f"mock_{idx}")),
                    "rank": idx,
                    "explanation": (
                        f"Great match in {cand.get('location', 'the city')} offering "
                        f"{', '.join(cand.get('cuisines', ['fine dining']))} with a strong {cand.get('rating', '4.5')} rating."
                    ),
                    "highlights": ["Highly rated", f"{cand.get('budget_band', 'medium')} budget"],
                }
            )

        output = {
            "summary": "Here are the top dining recommendations tailored to your preferences.",
            "recommendations": recs,
        }
        return json.dumps(output)
