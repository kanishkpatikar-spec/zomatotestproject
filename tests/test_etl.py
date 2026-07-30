"""Tests for the ETL pipeline — validates the output Parquet file.

These tests run AFTER the ETL has been executed and assume
``data/processed/restaurants.parquet`` exists on disk.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

# ── Constants ──
PARQUET_PATH = Path("data/processed/restaurants.parquet")

# Required columns per architecture.md §5.2
REQUIRED_COLUMNS = {
    "id",
    "name",
    "location",
    "cuisines",
    "rating",
    "cost_for_two",
    "budget_band",
}

VALID_BUDGET_BANDS = {"low", "medium", "high"}


# ── Fixtures ──


@pytest.fixture(scope="module")
def df() -> pd.DataFrame:
    """Load the processed Parquet file."""
    if not PARQUET_PATH.exists():
        pytest.skip(
            f"Parquet file not found at {PARQUET_PATH}. Run 'python scripts/run_etl.py' first."
        )
    return pd.read_parquet(PARQUET_PATH)


# ── Schema Tests ──


class TestSchema:
    """Verify the output Parquet has the expected canonical schema."""

    def test_required_columns_present(self, df: pd.DataFrame) -> None:
        """All required columns from architecture.md §5.2 must exist."""
        actual = set(df.columns)
        missing = REQUIRED_COLUMNS - actual
        assert not missing, f"Missing required columns: {missing}"

    def test_id_column_is_string(self, df: pd.DataFrame) -> None:
        # pandas 3.0+ may use StringDtype instead of object
        assert pd.api.types.is_string_dtype(df["id"]), "id column should be string type"

    def test_rating_column_is_float(self, df: pd.DataFrame) -> None:
        assert pd.api.types.is_float_dtype(df["rating"]), "rating column should be float"

    def test_cost_for_two_is_integer(self, df: pd.DataFrame) -> None:
        assert pd.api.types.is_integer_dtype(df["cost_for_two"]), "cost_for_two should be integer"

    def test_cuisines_is_list(self, df: pd.DataFrame) -> None:
        """Each cuisines value should be a list or array of strings."""
        import numpy as np

        sample = df["cuisines"].iloc[0]
        # Parquet round-trips Python lists as numpy arrays
        assert isinstance(sample, (list, np.ndarray)), (
            f"cuisines should be list/array, got {type(sample)}"
        )

    def test_budget_band_is_string(self, df: pd.DataFrame) -> None:
        # pandas 3.0+ may use StringDtype instead of object
        assert pd.api.types.is_string_dtype(df["budget_band"]), "budget_band should be string type"


# ── Data Quality Tests ──


class TestDataQuality:
    """Validate data quality constraints after ETL."""

    def test_row_count_positive(self, df: pd.DataFrame) -> None:
        """Output must contain at least 1 row."""
        assert len(df) > 0, "Parquet has zero rows"

    def test_row_count_reasonable(self, df: pd.DataFrame) -> None:
        """Output should retain a significant portion of unique restaurants.

        The raw dataset has ~51k rows but heavy duplication by (name, location)
        across listing types. After dedup, ~9k unique restaurants is expected.
        """
        assert len(df) > 5_000, (
            f"Only {len(df)} rows — expected at least 5,000 after cleaning. "
            "Check normalization thresholds."
        )

    def test_no_null_ratings(self, df: pd.DataFrame) -> None:
        """All ratings must be non-null after cleaning."""
        null_count = df["rating"].isna().sum()
        assert null_count == 0, f"{null_count} null ratings found"

    def test_ratings_in_range(self, df: pd.DataFrame) -> None:
        """All ratings must be between 0 and 5 inclusive."""
        out_of_range = df[(df["rating"] < 0) | (df["rating"] > 5)]
        assert len(out_of_range) == 0, (
            f"{len(out_of_range)} ratings outside [0, 5] range"
        )

    def test_no_null_cost_for_two(self, df: pd.DataFrame) -> None:
        null_count = df["cost_for_two"].isna().sum()
        assert null_count == 0, f"{null_count} null cost_for_two values"

    def test_cost_for_two_positive(self, df: pd.DataFrame) -> None:
        negative = df[df["cost_for_two"] < 0]
        assert len(negative) == 0, f"{len(negative)} negative cost_for_two values"

    def test_budget_bands_valid(self, df: pd.DataFrame) -> None:
        """All budget_band values must be one of low/medium/high."""
        invalid = set(df["budget_band"].unique()) - VALID_BUDGET_BANDS
        assert not invalid, f"Invalid budget bands: {invalid}"

    def test_budget_bands_all_populated(self, df: pd.DataFrame) -> None:
        """Every record must have a budget_band assigned."""
        null_count = df["budget_band"].isna().sum()
        assert null_count == 0, f"{null_count} records missing budget_band"

    def test_no_null_names(self, df: pd.DataFrame) -> None:
        null_count = df["name"].isna().sum()
        assert null_count == 0, f"{null_count} null restaurant names"

    def test_no_null_locations(self, df: pd.DataFrame) -> None:
        null_count = df["location"].isna().sum()
        assert null_count == 0, f"{null_count} null locations"

    def test_ids_unique(self, df: pd.DataFrame) -> None:
        """All IDs must be unique."""
        dup_count = df["id"].duplicated().sum()
        assert dup_count == 0, f"{dup_count} duplicate IDs"

    def test_no_duplicate_name_location(self, df: pd.DataFrame) -> None:
        """No duplicate (name, location) pairs should remain."""
        dup_count = df.duplicated(subset=["name", "location"]).sum()
        assert dup_count == 0, f"{dup_count} duplicate (name, location) pairs"


# ── Normalization Unit Tests (independent of Parquet file) ──


class TestNormalizationFunctions:
    """Unit tests for individual normalization helpers."""

    def test_parse_rating_fraction(self) -> None:
        from src.data.normalization import parse_rating

        series = pd.Series(["4.1/5", "3.5/5", "NEW", "-", None, "2.0/5"])
        result = parse_rating(series)
        assert result.iloc[0] == pytest.approx(4.1)
        assert result.iloc[1] == pytest.approx(3.5)
        assert pd.isna(result.iloc[2])  # NEW
        assert pd.isna(result.iloc[3])  # -
        assert pd.isna(result.iloc[4])  # None
        assert result.iloc[5] == pytest.approx(2.0)

    def test_parse_cost_for_two(self) -> None:
        from src.data.normalization import parse_cost_for_two

        series = pd.Series(["800", "1,200", "₹500", None, ""])
        result = parse_cost_for_two(series)
        assert result.iloc[0] == 800
        assert result.iloc[1] == 1200
        assert result.iloc[2] == 500
        assert pd.isna(result.iloc[3])
        assert pd.isna(result.iloc[4])

    def test_normalize_location(self) -> None:
        from src.data.normalization import normalize_location

        series = pd.Series(["  banashankari  ", "INDIRANAGAR", "koramangala"])
        result = normalize_location(series)
        assert result.iloc[0] == "Banashankari"
        assert result.iloc[1] == "Indiranagar"
        assert result.iloc[2] == "Koramangala"

    def test_split_cuisines(self) -> None:
        from src.data.normalization import split_cuisines

        series = pd.Series(["North Indian, Mughlai, Chinese", "", None])
        result = split_cuisines(series)
        assert result.iloc[0] == ["North Indian", "Mughlai", "Chinese"]
        assert result.iloc[1] == []
        assert result.iloc[2] == []

    def test_assign_budget_band(self) -> None:
        from src.data.normalization import assign_budget_band

        costs = pd.Series([200, 500, 800, 1500, 2000])
        bands = assign_budget_band(costs, low_upper=500, medium_upper=1500)
        assert list(bands) == ["low", "low", "medium", "medium", "high"]

    def test_parse_bool_field(self) -> None:
        from src.data.normalization import parse_bool_field

        series = pd.Series(["Yes", "No", "yes", "NO"])
        result = parse_bool_field(series)
        assert list(result) == [True, False, True, False]
