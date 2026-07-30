"""Prompt builder for LLM recommendation engine."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.models.preferences import UserPreferences
from src.models.restaurant import Restaurant

# Locate prompts directory relative to workspace root (two levels up from src/llm/prompts.py)
WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROMPT_PATH = WORKSPACE_ROOT / "prompts" / "recommendation_v1.txt"


def load_prompt_template(template_path: Path | str = DEFAULT_PROMPT_PATH) -> tuple[str, str]:
    """Load and parse the system and user prompt templates from file.

    Parameters
    ----------
    template_path:
        Path to the versioned prompt template file.

    Returns
    -------
    tuple[str, str]
        A tuple containing (system_prompt_template, user_prompt_template).

    Raises
    ------
    FileNotFoundError
        If the template file does not exist at the resolved path.
    ValueError
        If the template file is missing required delimiters.
    """
    path = Path(template_path)
    if not path.is_absolute():
        path = WORKSPACE_ROOT / path
    if not path.exists():
        raise FileNotFoundError(f"Prompt template not found at {path}")

    content = path.read_text(encoding="utf-8")
    system_delimiter = "### SYSTEM PROMPT ###"
    user_delimiter = "### USER PROMPT ###"

    if system_delimiter not in content or user_delimiter not in content:
        raise ValueError(f"Prompt template {path} missing required delimiters.")

    parts = content.split(user_delimiter)
    system_part = parts[0].replace(system_delimiter, "").strip()
    user_part = parts[1].strip()
    return system_part, user_part


def build_recommendation_prompt(
    preferences: UserPreferences,
    candidates: list[Restaurant],
    template_path: Path | str = DEFAULT_PROMPT_PATH,
) -> list[dict[str, str]]:
    """Build OpenAI/Groq-compatible messages list for chat completions.

    Parameters
    ----------
    preferences:
        The validated user preferences.
    candidates:
        Pre-filtered candidate restaurants from the domain/repository layer.
    template_path:
        Path to the versioned prompt template file.

    Returns
    -------
    list[dict[str, str]]
        List of formatted message dicts with 'role' and 'content' keys.
    """
    system_template, user_template = load_prompt_template(template_path)

    candidate_dicts = [r.to_candidate_dict() for r in candidates]
    candidates_json = json.dumps(candidate_dicts, indent=2, ensure_ascii=False)

    user_content = user_template.format(
        location=preferences.location,
        budget=preferences.budget,
        cuisine=preferences.cuisine if preferences.cuisine else "Any",
        min_rating=preferences.min_rating if preferences.min_rating > 0 else "None (0.0+)",
        additional_preferences=(
            preferences.additional_preferences
            if preferences.additional_preferences
            else "None specified"
        ),
        top_n=preferences.top_n,
        candidates_json=candidates_json,
    )

    return [
        {"role": "system", "content": system_template},
        {"role": "user", "content": user_content},
    ]
