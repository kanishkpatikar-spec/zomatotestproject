"""Parser for LLM recommendation JSON outputs with anti-hallucination validation."""
from __future__ import annotations

import json
import logging
from typing import Any

logger = logging.getLogger(__name__)


def clean_json_text(raw_text: str) -> str:
    """Strip markdown code fences and excess whitespace from raw text."""
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def parse_llm_response(
    raw_text: str,
    valid_candidate_ids: set[str] | list[str],
    top_n: int | None = None,
) -> dict[str, Any]:
    """Parse Groq JSON response, strip hallucinated IDs, and re-sequence ranks.

    Parameters
    ----------
    raw_text:
        The raw output string from the LLM.
    valid_candidate_ids:
        List or set of valid restaurant IDs from the filter stage.
    top_n:
        Optional cap for the maximum number of recommendations to return.

    Returns
    -------
    dict[str, Any]
        A structured dictionary containing:
        - 'summary': Optional string summary.
        - 'recommendations': List of validated recommendation dictionaries with sequential ranks.

    Raises
    ------
    ValueError
        If the raw text cannot be parsed as JSON or lacks required structure.
    """
    cleaned_text = clean_json_text(raw_text)
    try:
        data = json.loads(cleaned_text)
    except json.JSONDecodeError as e:
        logger.error("Failed to decode LLM response JSON: %s", e)
        raise ValueError(f"Invalid JSON from LLM: {e}") from e

    if not isinstance(data, dict):
        raise ValueError("LLM JSON output must be a dictionary.")

    summary = data.get("summary")
    if summary is not None and not isinstance(summary, str):
        summary = str(summary)

    raw_recs = data.get("recommendations", [])
    if not isinstance(raw_recs, list):
        raise ValueError("LLM output missing valid 'recommendations' list.")

    valid_id_set = set(valid_candidate_ids)
    validated_recs: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    # Filter out hallucinations and duplicates
    for item in raw_recs:
        if not isinstance(item, dict):
            continue
        rest_id = item.get("restaurant_id")
        if rest_id is not None and not isinstance(rest_id, str):
            rest_id = str(rest_id)

        if rest_id not in valid_id_set:
            logger.warning("Stripping hallucinated or invalid restaurant ID: %s", rest_id)
            continue

        if rest_id in seen_ids:
            logger.warning("Stripping duplicate restaurant ID in LLM output: %s", rest_id)
            continue

        seen_ids.add(rest_id)
        explanation = item.get("explanation", "")
        if not explanation or not isinstance(explanation, str):
            explanation = "Recommended based on overall rating and matching user preferences."

        highlights = item.get("highlights", [])
        if not isinstance(highlights, list):
            highlights = []
        highlights = [str(h) for h in highlights if h]

        validated_recs.append(
            {
                "restaurant_id": rest_id,
                "explanation": explanation.strip(),
                "highlights": highlights,
            }
        )

    # Backfill from unselected valid candidates if we fell short of target count
    target_count = (
        len(valid_candidate_ids)
        if top_n is None
        else min(top_n, len(valid_candidate_ids))
    )
    if len(validated_recs) < target_count:
        logger.warning(
            "LLM returned only %d valid recommendations out of target %d. Backfilling from available candidates.",
            len(validated_recs),
            target_count,
        )
        for cid in valid_candidate_ids:
            if cid not in seen_ids and len(validated_recs) < target_count:
                seen_ids.add(cid)
                validated_recs.append(
                    {
                        "restaurant_id": cid,
                        "explanation": "Recommended based on overall aggregate rating and matching your location and budget preferences.",
                        "highlights": ["Top rated match", "Verified candidate"],
                    }
                )

    # Apply top_n cap if specified
    if top_n is not None and len(validated_recs) > top_n:
        validated_recs = validated_recs[:top_n]

    # Re-assign clean, sequential ranks starting from 1 (backfill rank order)
    for idx, rec in enumerate(validated_recs, start=1):
        rec["rank"] = idx

    return {
        "summary": summary,
        "recommendations": validated_recs,
    }
