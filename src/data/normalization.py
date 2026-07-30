"""Data normalization — clean, transform, and enrich raw restaurant records.

Responsibilities:
    - Parse rating strings (e.g. "4.1/5") to float
    - Parse cost_for_two to integer INR
    - Normalize location strings (trim, title-case)
    - Split multi-cuisine strings into list[str]
    - Map cost → budget_band (low / medium / high)
    - Generate stable record IDs
    - Drop / fix null or invalid ratings
    - Deduplicate by name + location
"""

from __future__ import annotations

import hashlib
import logging
import re

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ── Budget band thresholds (INR for two people) ────────────────────────
# These defaults follow architecture.md §4.2. They can be overridden after
# inspecting the actual cost distribution during ETL.
BUDGET_LOW_UPPER = 500       # ₹0 – ₹500 → "low"
BUDGET_MEDIUM_UPPER = 1500   # ₹501 – ₹1500 → "medium"
                              # ₹1501+ → "high"


# ── Individual transform helpers ───────────────────────────────────────


def parse_rating(series: pd.Series) -> pd.Series:
    """Convert rating strings like '4.1/5', 'NEW', '-' to numeric floats.

    Non-parseable values become NaN.
    """

    def _parse(val):
        if pd.isna(val):
            return np.nan
        val_str = str(val).strip()
        # Common non-numeric sentinels in Zomato data
        if val_str.lower() in ("new", "-", "", "nan", "none"):
            return np.nan
        # "4.1/5" → 4.1
        match = re.match(r"^([\d.]+)\s*/\s*5", val_str)
        if match:
            try:
                return float(match.group(1))
            except ValueError:
                return np.nan
        # Plain numeric
        try:
            return float(val_str)
        except ValueError:
            return np.nan

    return series.apply(_parse)


def parse_cost_for_two(series: pd.Series) -> pd.Series:
    """Parse cost strings (e.g. '800', '1,200') to integer INR.

    Handles commas, currency symbols, and whitespace.
    Non-parseable values become NaN.
    """

    def _parse(val):
        if pd.isna(val):
            return np.nan
        val_str = str(val).strip()
        # Remove currency symbols, commas, spaces
        val_str = re.sub(r"[₹$,\s]", "", val_str)
        if not val_str:
            return np.nan
        try:
            return int(float(val_str))
        except ValueError:
            return np.nan

    return series.apply(_parse)


def normalize_location(series: pd.Series) -> pd.Series:
    """Trim whitespace and apply title-case to location strings."""
    return series.astype(str).str.strip().str.title()


def split_cuisines(series: pd.Series) -> pd.Series:
    """Split comma-separated cuisine strings into list[str], trimmed and title-cased.

    Example: 'North Indian, Mughlai, Chinese' → ['North Indian', 'Mughlai', 'Chinese']
    """

    def _split(val):
        if pd.isna(val) or str(val).strip() == "":
            return []
        return [c.strip().title() for c in str(val).split(",") if c.strip()]

    return series.apply(_split)


def parse_bool_field(series: pd.Series) -> pd.Series:
    """Convert 'Yes'/'No' strings to boolean."""
    return series.astype(str).str.strip().str.lower().map(
        {"yes": True, "no": False}
    )


def assign_budget_band(
    cost_series: pd.Series,
    low_upper: int = BUDGET_LOW_UPPER,
    medium_upper: int = BUDGET_MEDIUM_UPPER,
) -> pd.Series:
    """Map cost_for_two to a budget band.

    | Band   | Range            |
    |--------|------------------|
    | low    | 0 – low_upper    |
    | medium | low_upper+1 – medium_upper |
    | high   | medium_upper+1+  |
    """
    conditions = [
        cost_series <= low_upper,
        (cost_series > low_upper) & (cost_series <= medium_upper),
        cost_series > medium_upper,
    ]
    choices = ["low", "medium", "high"]
    return pd.Series(
        np.select(conditions, choices, default="medium"),
        index=cost_series.index,
    )


def clean_name_mojibake(series: pd.Series) -> pd.Series:
    """Clean mojibake in restaurant names caused by repeated utf-8/cp1252 encoding.
    
    Examples:
        SantÃƒÂƒ...© -> Santé
        CafÃƒÂƒ...© -> Café
    """
    mapping = {
        '©': 'é',
        '¨': 'è',
        '±': 'ñ',
        '¢': 'â',
        '°': '°',
        '»': 'û',
        'ª': 'ê',
        '’': "'",
    }
    
    def _clean(val):
        if pd.isna(val):
            return val
        val_str = str(val)
        # Match 'Ã' followed by any non-alphanumeric, non-space chars, ending in a mapped char
        def repl(m):
            return mapping.get(m.group(1), m.group(0))
        # Use re.sub to fix
        return re.sub(r'Ã[^a-zA-Z0-9\s]*([©¨±¢°»ª’])', repl, val_str)
        
    return series.apply(_clean)


def generate_ids(df: pd.DataFrame) -> pd.Series:
    """Generate a stable unique ID per record using hash of name + location + index.

    This ensures reproducibility across ETL runs.
    """

    def _hash_row(row):
        key = f"{row.get('name', '')}|{row.get('location', '')}|{row.name}"
        return hashlib.md5(key.encode("utf-8")).hexdigest()[:12]

    return df.apply(_hash_row, axis=1)


# ── Orchestrated normalization pipeline ─────────────────────────────────


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    """Apply all normalization and cleaning steps to a renamed DataFrame.

    Expected input columns (after ``ingestion.select_and_rename``):
        name, address, location, cuisines, rating, votes, cost_for_two,
        online_order, book_table, rest_type, url

    Steps:
        1. Parse rating
        2. Drop null / invalid ratings
        3. Parse cost_for_two
        4. Fill missing cost with median
        5. Normalize location
        6. Split cuisines
        7. Parse boolean fields
        8. Assign budget_band
        9. Deduplicate by name + location
        10. Generate stable IDs
        11. Log ETL stats

    Returns
    -------
    pd.DataFrame
        Cleaned DataFrame with canonical schema.
    """
    rows_in = len(df)
    logger.info("Starting normalization — %d rows in", rows_in)

    # Clean mojibake in names
    if "name" in df.columns:
        df["name"] = clean_name_mojibake(df["name"])

    # 1. Parse rating
    df = df.copy()
    df["rating"] = parse_rating(df["rating"])

    # Track null stats before dropping
    null_counts = df.isnull().sum()
    logger.info("Null counts before cleaning:\n%s", null_counts.to_string())

    # 2. Drop rows with null/invalid ratings
    before_drop = len(df)
    df = df.dropna(subset=["rating"])
    df = df[df["rating"].between(0, 5)]
    logger.info(
        "Dropped %d rows with null/invalid ratings (%.1f%%)",
        before_drop - len(df),
        (before_drop - len(df)) / before_drop * 100 if before_drop else 0,
    )

    # 3. Parse cost_for_two
    df["cost_for_two"] = parse_cost_for_two(df["cost_for_two"])

    # 4. Fill missing cost with median
    cost_null_count = df["cost_for_two"].isna().sum()
    if cost_null_count > 0:
        median_cost = df["cost_for_two"].median()
        logger.info(
            "Filling %d null cost_for_two values with median ₹%d",
            cost_null_count,
            int(median_cost),
        )
        df["cost_for_two"] = df["cost_for_two"].fillna(median_cost)
    df["cost_for_two"] = df["cost_for_two"].astype(int)

    # 5. Normalize location
    df["location"] = normalize_location(df["location"])

    # 6. Split cuisines into list
    df["cuisines"] = split_cuisines(df["cuisines"])

    # 7. Parse boolean fields
    for col in ("online_order", "book_table"):
        if col in df.columns:
            df[col] = parse_bool_field(df[col])

    # 8. Assign budget band (calibrate thresholds from data)
    cost_percentiles = df["cost_for_two"].quantile([0.33, 0.67])
    low_th = int(cost_percentiles.iloc[0])
    med_th = int(cost_percentiles.iloc[1])
    logger.info(
        "Budget band thresholds calibrated from data: low ≤ ₹%d, medium ≤ ₹%d, high > ₹%d",
        low_th,
        med_th,
        med_th,
    )
    df["budget_band"] = assign_budget_band(df["cost_for_two"], low_th, med_th)

    # 9. Deduplicate by name + location
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["name", "location"], keep="first")
    logger.info(
        "Deduplicated: %d → %d rows (%d removed)",
        before_dedup,
        len(df),
        before_dedup - len(df),
    )

    # 10. Generate stable IDs
    df["id"] = generate_ids(df)

    # 11. Reorder columns: id first, then canonical fields
    canonical_order = [
        "id",
        "name",
        "location",
        "cuisines",
        "rating",
        "cost_for_two",
        "budget_band",
        "address",
        "votes",
        "online_order",
        "book_table",
        "rest_type",
        "url",
    ]
    # Only include columns that exist
    ordered_cols = [c for c in canonical_order if c in df.columns]
    df = df[ordered_cols].reset_index(drop=True)

    # 12. Log final ETL stats
    rows_out = len(df)
    logger.info("Normalization complete — %d rows out (%.1f%% retained)", rows_out, rows_out / rows_in * 100 if rows_in else 0)
    _log_budget_distribution(df)

    return df


def _log_budget_distribution(df: pd.DataFrame) -> None:
    """Log the distribution of budget bands."""
    dist = df["budget_band"].value_counts()
    logger.info("Budget band distribution:\n%s", dist.to_string())
