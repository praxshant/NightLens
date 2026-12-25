"""Shared paths and business constants for NightLens."""
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "dataset"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"
DOCS_DIR = ROOT / "docs"
IST = "Asia/Kolkata"
LAUNCH_TS = "2026-09-28 00:00:00"
GROSS_MARGIN_ON_GOODS = 0.22
PACKAGING_COST = 7.0
NIGHT_STORE_COST = 2300.0


def ensure_output_dirs() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
