"""
utils.py
--------
Shared helper functions for the scraper.
"""
import csv
import logging
import os
from pathlib import Path

import pandas as pd

logger = logging.getLogger("pm_surya_ghar")


def setup_logging(log_dir: Path) -> None:
    """Configure structured logging to both console and file."""
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "scraper.log"

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # File handler — full debug trace
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(formatter)

    # Console handler — info and above
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(formatter)

    root = logging.getLogger("pm_surya_ghar")
    root.setLevel(logging.DEBUG)
    root.addHandler(fh)
    root.addHandler(ch)


def init_csv(filepath: Path, headers: list[str]) -> None:
    """Create a CSV file with headers if it doesn't already exist."""
    if not filepath.exists():
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(headers)
        logger.debug(f"Initialised CSV: {filepath.name}")


def append_csv_row(filepath: Path, row: list) -> None:
    """Append a single row to a CSV file."""
    with open(filepath, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(row)


def load_processed_pairs(filepath: Path) -> set[tuple[str, str]]:
    """Load already-scraped (state, district) pairs for resume support."""
    pairs: set[tuple[str, str]] = set()
    if filepath.exists() and filepath.stat().st_size > 0:
        try:
            df = pd.read_csv(filepath)
            for _, row in df.iterrows():
                pairs.add(
                    (str(row["state_name"]).strip(), str(row["district_name"]).strip())
                )
            logger.info(f"Resume: skipping {len(pairs)} already-scraped pairs")
        except Exception as e:
            logger.warning(f"Could not read existing CSV for resume: {e}")
    return pairs


def export_excel(csv_path: Path, xlsx_path: Path) -> None:
    """Convert the final CSV to an Excel workbook."""
    try:
        df = pd.read_csv(csv_path)
        df.to_excel(xlsx_path, index=False, engine="xlsxwriter")
        logger.info(f"Excel export: {xlsx_path.name} ({len(df):,} rows)")
    except Exception as e:
        logger.error(f"Excel export failed: {e}")


def validate_dataset(csv_path: Path) -> dict:
    """Run quick sanity checks on the final dataset and return stats."""
    df = pd.read_csv(csv_path)
    stats = {
        "total_rows": len(df),
        "unique_states": df["state_name"].nunique(),
        "unique_districts": df["district_name"].nunique(),
        "unique_vendors": df["vendor_id"].nunique(),
        "rows_with_installations": int((df["district_installations"] > 0).sum()),
        "total_installations": int(df["district_installations"].sum()),
        "total_capacity_kw": float(df["district_capacity_kw"].sum()),
        "null_vendor_names": int(df["vendor_name"].isna().sum()),
    }
    logger.info(
        f"Validation: {stats['total_rows']:,} rows | "
        f"{stats['unique_states']} states | "
        f"{stats['unique_districts']} districts | "
        f"{stats['unique_vendors']:,} unique vendors"
    )
    return stats
