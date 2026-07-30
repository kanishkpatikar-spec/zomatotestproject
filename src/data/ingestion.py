"""Data ingestion module — downloads and loads the Hugging Face Zomato dataset.

Source: ManikaSaini/zomato-restaurant-recommendation
Expected raw columns:
    url, address, name, online_order, book_table, rate, votes, phone,
    location, rest_type, dish_liked, cuisines, approx_cost(for two people),
    reviews_list, menu_item, listed_in(type), listed_in(city)
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

# Hugging Face dataset identifier
DATASET_ID = "ManikaSaini/zomato-restaurant-recommendation"

# ── Field mapping from raw → canonical ──────────────────────────────────
RAW_TO_CANONICAL = {
    "name": "name",
    "address": "address",
    "location": "location",
    "cuisines": "cuisines",
    "rate": "rating",
    "votes": "votes",
    "approx_cost(for two people)": "cost_for_two",
    "online_order": "online_order",
    "book_table": "book_table",
    "rest_type": "rest_type",
    "url": "url",
}


def load_from_huggingface(
    dataset_id: str = DATASET_ID,
    cache_dir: str | Path | None = None,
) -> pd.DataFrame:
    """Download the Zomato dataset from Hugging Face and return as a DataFrame.

    Parameters
    ----------
    dataset_id:
        Hugging Face dataset identifier.
    cache_dir:
        Optional directory to cache the raw download.

    Returns
    -------
    pd.DataFrame
        Raw dataset with original column names.
    """
    from datasets import load_dataset

    logger.info("Downloading dataset '%s' from Hugging Face …", dataset_id)

    kwargs: dict = {"path": dataset_id, "split": "train"}
    if cache_dir:
        kwargs["cache_dir"] = str(cache_dir)

    hf_dataset = load_dataset(**kwargs)
    df = hf_dataset.to_pandas()

    logger.info(
        "Downloaded %d rows, %d columns: %s",
        len(df),
        len(df.columns),
        list(df.columns),
    )
    return df


def select_and_rename(df: pd.DataFrame) -> pd.DataFrame:
    """Select relevant columns and rename to canonical schema.

    Columns not present in the raw data are silently skipped.
    """
    available = {k: v for k, v in RAW_TO_CANONICAL.items() if k in df.columns}
    missing = set(RAW_TO_CANONICAL) - set(available)
    if missing:
        logger.warning("Missing raw columns (skipped): %s", missing)

    selected = df[list(available.keys())].rename(columns=available)
    logger.info("Selected %d columns → %s", len(selected.columns), list(selected.columns))
    return selected
