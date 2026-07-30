"""Restaurant repository — in-memory data access layer over the processed Parquet.

See architecture.md §5.3 (Parquet + in-memory DataFrame at runtime) and
implementation-plan.md §2.2.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd

from src.models.restaurant import Restaurant

logger = logging.getLogger(__name__)


class RestaurantRepository:
    """Read-only repository that loads the processed Parquet into an in-memory
    DataFrame and provides typed query helpers.

    Parameters
    ----------
    parquet_path:
        Path to the processed ``restaurants.parquet`` file.
    """

    def __init__(self, parquet_path: str | Path) -> None:
        self._path = Path(parquet_path)
        self._df: pd.DataFrame = pd.DataFrame()
        self._load()

    def _load(self) -> None:
        """Load the Parquet file into memory."""
        if not self._path.exists():
            raise FileNotFoundError(
                f"Parquet file not found at {self._path}. "
                "Run 'python scripts/run_etl.py' first."
            )

        start = time.perf_counter()
        self._df = pd.read_parquet(self._path)
        elapsed = time.perf_counter() - start
        logger.info(
            "Loaded %d restaurants from %s in %.3f s",
            len(self._df),
            self._path,
            elapsed,
        )

    # ── Public API ──────────────────────────────────────────────────────

    @property
    def dataframe(self) -> pd.DataFrame:
        """Return the underlying DataFrame (read-only access)."""
        return self._df

    @property
    def count(self) -> int:
        """Total number of restaurants in the repository."""
        return len(self._df)

    def get_all(self) -> list[Restaurant]:
        """Return all restaurants as typed model instances."""
        return self._rows_to_models(self._df)

    def get_by_id(self, restaurant_id: str) -> Restaurant | None:
        """Look up a single restaurant by its stable ID.

        Returns None if not found.
        """
        matches = self._df[self._df["id"] == restaurant_id]
        if matches.empty:
            return None
        return self._row_to_model(matches.iloc[0])

    def get_by_ids(self, ids: list[str]) -> list[Restaurant]:
        """Return restaurants for a list of IDs, preserving order.

        IDs not found in the dataset are silently skipped.
        """
        matches = self._df[self._df["id"].isin(ids)]
        # Preserve the requested order
        id_order = {rid: idx for idx, rid in enumerate(ids)}
        rows = matches.to_dict("records")
        rows.sort(key=lambda r: id_order.get(r["id"], float("inf")))
        return [self._dict_to_model(r) for r in rows]

    def get_locations(self) -> list[str]:
        """Return sorted list of unique locations in the dataset."""
        return sorted(self._df["location"].dropna().unique().tolist())

    def get_cuisines(self) -> list[str]:
        """Return sorted list of unique cuisines across all restaurants.

        Each restaurant may have multiple cuisines; this explodes and
        deduplicates them.
        """
        all_cuisines: set[str] = set()
        for cuisines in self._df["cuisines"]:
            if isinstance(cuisines, (list, np.ndarray)):
                all_cuisines.update(c for c in cuisines if c)
        return sorted(all_cuisines)

    def filter_dataframe(self, mask: pd.Series) -> pd.DataFrame:
        """Apply a boolean mask and return the filtered DataFrame."""
        return self._df[mask].copy()

    # ── Internal helpers ────────────────────────────────────────────────

    @staticmethod
    def _row_to_model(row: pd.Series) -> Restaurant:
        """Convert a single DataFrame row to a Restaurant model."""
        cuisines = row.get("cuisines", [])
        if isinstance(cuisines, np.ndarray):
            cuisines = cuisines.tolist()

        return Restaurant(
            id=str(row["id"]),
            name=str(row["name"]),
            location=str(row["location"]),
            cuisines=cuisines if isinstance(cuisines, list) else [],
            rating=float(row["rating"]),
            cost_for_two=int(row["cost_for_two"]),
            budget_band=str(row["budget_band"]),
            address=row.get("address") if pd.notna(row.get("address")) else None,
            votes=int(row["votes"]) if pd.notna(row.get("votes")) else None,
            online_order=bool(row["online_order"]) if pd.notna(row.get("online_order")) else None,
            book_table=bool(row["book_table"]) if pd.notna(row.get("book_table")) else None,
            rest_type=str(row["rest_type"]) if pd.notna(row.get("rest_type")) else None,
        )

    @staticmethod
    def _dict_to_model(d: dict) -> Restaurant:
        """Convert a dict (from to_dict) to a Restaurant model."""
        cuisines = d.get("cuisines", [])
        if isinstance(cuisines, np.ndarray):
            cuisines = cuisines.tolist()

        return Restaurant(
            id=str(d["id"]),
            name=str(d["name"]),
            location=str(d["location"]),
            cuisines=cuisines if isinstance(cuisines, list) else [],
            rating=float(d["rating"]),
            cost_for_two=int(d["cost_for_two"]),
            budget_band=str(d["budget_band"]),
            address=d.get("address") if pd.notna(d.get("address")) else None,
            votes=int(d["votes"]) if pd.notna(d.get("votes")) else None,
            online_order=bool(d["online_order"]) if pd.notna(d.get("online_order")) else None,
            book_table=bool(d["book_table"]) if pd.notna(d.get("book_table")) else None,
            rest_type=str(d["rest_type"]) if pd.notna(d.get("rest_type")) else None,
        )

    @classmethod
    def _rows_to_models(cls, df: pd.DataFrame) -> list[Restaurant]:
        """Convert a DataFrame to a list of Restaurant models."""
        return [cls._row_to_model(row) for _, row in df.iterrows()]
