#!/usr/bin/env python
"""Standalone ETL entrypoint for the Zomato restaurant dataset.

Usage:
    python scripts/run_etl.py [--output PATH] [--cache-dir PATH]

This script:
    1. Downloads the dataset from Hugging Face (or uses cached copy)
    2. Selects and renames relevant columns
    3. Cleans, normalizes, and enriches the data
    4. Writes the processed output to Parquet

The output Parquet is the single source of truth consumed by the
application at runtime.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

# Ensure the project root is on sys.path so `src.*` imports work
_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from src.data.ingestion import load_from_huggingface, select_and_rename
from src.data.normalization import normalize


def setup_logging(level: str = "INFO") -> None:
    """Configure structured logging for the ETL pipeline."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def run_etl(output_path: Path, cache_dir: Path | None = None) -> Path:
    """Execute the full ETL pipeline.

    Parameters
    ----------
    output_path:
        Destination path for the processed Parquet file.
    cache_dir:
        Optional directory to cache the raw HF download.

    Returns
    -------
    Path
        The path to the written Parquet file.
    """
    logger = logging.getLogger("etl")
    start = time.perf_counter()

    # ── Step 1: Ingest ──
    logger.info("=" * 60)
    logger.info("STEP 1/3 — Data Ingestion")
    logger.info("=" * 60)
    raw_df = load_from_huggingface(cache_dir=cache_dir)
    logger.info("Raw dataset shape: %s", raw_df.shape)

    # ── Step 2: Select & Rename ──
    logger.info("=" * 60)
    logger.info("STEP 2/3 — Column Selection & Rename")
    logger.info("=" * 60)
    renamed_df = select_and_rename(raw_df)

    # ── Step 3: Normalize & Clean ──
    logger.info("=" * 60)
    logger.info("STEP 3/3 — Normalization & Cleaning")
    logger.info("=" * 60)
    clean_df = normalize(renamed_df)

    # ── Write output ──
    output_path.parent.mkdir(parents=True, exist_ok=True)
    clean_df.to_parquet(output_path, index=False, engine="pyarrow")

    elapsed = time.perf_counter() - start
    logger.info("=" * 60)
    logger.info("ETL COMPLETE")
    logger.info("  Output : %s", output_path.resolve())
    logger.info("  Rows   : %d", len(clean_df))
    logger.info("  Columns: %s", list(clean_df.columns))
    logger.info("  Size   : %.2f MB", output_path.stat().st_size / (1024 * 1024))
    logger.info("  Elapsed: %.1f s", elapsed)
    logger.info("=" * 60)

    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the Zomato dataset ETL pipeline.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/processed/restaurants.parquet"),
        help="Output Parquet file path (default: data/processed/restaurants.parquet)",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("data/raw"),
        help="Directory to cache the raw HF download (default: data/raw)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level (default: INFO)",
    )
    args = parser.parse_args()

    setup_logging(args.log_level)
    run_etl(output_path=args.output, cache_dir=args.cache_dir)


if __name__ == "__main__":
    main()
