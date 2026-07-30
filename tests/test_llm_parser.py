"""Unit tests for the LLM response parser and anti-hallucination validation."""
import json
import pytest
from src.llm.parser import clean_json_text, parse_llm_response


class TestCleanJsonText:
    def test_strip_code_fences_json(self):
        raw = "```json\n{\"summary\": \"test\", \"recommendations\": []}\n```"
        cleaned = clean_json_text(raw)
        assert cleaned == "{\"summary\": \"test\", \"recommendations\": []}"

    def test_strip_code_fences_plain(self):
        raw = "```\n{\"summary\": \"test\", \"recommendations\": []}\n```"
        cleaned = clean_json_text(raw)
        assert cleaned == "{\"summary\": \"test\", \"recommendations\": []}"

    def test_no_fences_unchanged(self):
        raw = "{\"summary\": \"test\", \"recommendations\": []}"
        assert clean_json_text(raw) == raw


class TestParseLlmResponse:
    @pytest.fixture
    def valid_ids(self):
        return ["rest_1", "rest_2", "rest_3", "rest_4", "rest_5"]

    def test_valid_json_response(self, valid_ids):
        payload = {
            "summary": "Top dining picks.",
            "recommendations": [
                {"restaurant_id": "rest_2", "rank": 1, "explanation": "Best Italian place.", "highlights": ["Cozy"]},
                {"restaurant_id": "rest_1", "rank": 2, "explanation": "Great budget choice.", "highlights": ["Cheap"]},
            ],
        }
        result = parse_llm_response(json.dumps(payload), valid_ids, top_n=2)
        assert result["summary"] == "Top dining picks."
        assert len(result["recommendations"]) == 2
        assert result["recommendations"][0]["restaurant_id"] == "rest_2"
        assert result["recommendations"][0]["rank"] == 1
        assert result["recommendations"][1]["restaurant_id"] == "rest_1"
        assert result["recommendations"][1]["rank"] == 2

    def test_malformed_json_raises_value_error(self, valid_ids):
        with pytest.raises(ValueError, match="Invalid JSON from LLM"):
            parse_llm_response("{not valid json", valid_ids)

    def test_non_dict_json_raises_value_error(self, valid_ids):
        with pytest.raises(ValueError, match="must be a dictionary"):
            parse_llm_response(json.dumps(["not", "a", "dict"]), valid_ids)

    def test_missing_recommendations_list_raises_error(self, valid_ids):
        with pytest.raises(ValueError, match="missing valid 'recommendations' list"):
            parse_llm_response(json.dumps({"summary": "no recs", "recommendations": "invalid"}), valid_ids)

    def test_hallucinated_ids_stripped_and_ranks_resequenced(self, valid_ids):
        payload = {
            "summary": "Picks with a hallucination.",
            "recommendations": [
                {"restaurant_id": "rest_3", "rank": 1, "explanation": "Valid place 3.", "highlights": []},
                {"restaurant_id": "fake_hallucinated_id", "rank": 2, "explanation": "Made up venue.", "highlights": []},
                {"restaurant_id": "rest_5", "rank": 3, "explanation": "Valid place 5.", "highlights": []},
            ],
        }
        # Ask for top_n=2 so valid places fill the requirement without backfill
        result = parse_llm_response(json.dumps(payload), valid_ids, top_n=2)
        recs = result["recommendations"]
        assert len(recs) == 2
        assert recs[0]["restaurant_id"] == "rest_3"
        assert recs[0]["rank"] == 1
        assert recs[1]["restaurant_id"] == "rest_5"
        assert recs[1]["rank"] == 2

    def test_backfill_from_unselected_candidates_when_output_is_short(self, valid_ids):
        payload = {
            "summary": "Only one recommendation returned.",
            "recommendations": [
                {"restaurant_id": "rest_4", "rank": 1, "explanation": "Great food.", "highlights": ["Tasty"]},
            ],
        }
        result = parse_llm_response(json.dumps(payload), valid_ids, top_n=3)
        recs = result["recommendations"]
        assert len(recs) == 3
        assert recs[0]["restaurant_id"] == "rest_4"
        assert recs[0]["rank"] == 1
        # Backfilled items
        assert recs[1]["restaurant_id"] == "rest_1"
        assert recs[1]["rank"] == 2
        assert recs[2]["restaurant_id"] == "rest_2"
        assert recs[2]["rank"] == 3

    def test_duplicate_id_in_output_is_ignored(self, valid_ids):
        payload = {
            "summary": "Duplicate ID testing.",
            "recommendations": [
                {"restaurant_id": "rest_2", "rank": 1, "explanation": "First mention.", "highlights": []},
                {"restaurant_id": "rest_2", "rank": 2, "explanation": "Duplicate mention.", "highlights": []},
                {"restaurant_id": "rest_3", "rank": 3, "explanation": "Second distinct.", "highlights": []},
            ],
        }
        result = parse_llm_response(json.dumps(payload), valid_ids, top_n=2)
        recs = result["recommendations"]
        assert len(recs) == 2
        assert recs[0]["restaurant_id"] == "rest_2"
        assert recs[0]["rank"] == 1
        assert recs[1]["restaurant_id"] == "rest_3"
        assert recs[1]["rank"] == 2

    def test_top_n_cap_enforced_when_llm_returns_too_many(self, valid_ids):
        payload = {
            "summary": "Too many recommendations.",
            "recommendations": [
                {"restaurant_id": "rest_1", "rank": 1, "explanation": "Place 1", "highlights": []},
                {"restaurant_id": "rest_2", "rank": 2, "explanation": "Place 2", "highlights": []},
                {"restaurant_id": "rest_3", "rank": 3, "explanation": "Place 3", "highlights": []},
            ],
        }
        result = parse_llm_response(json.dumps(payload), valid_ids, top_n=2)
        recs = result["recommendations"]
        assert len(recs) == 2
        assert recs[0]["restaurant_id"] == "rest_1"
        assert recs[1]["restaurant_id"] == "rest_2"
