"""Create audited, analysis-ready source tables without altering raw data."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.config import IST, PROCESSED_DIR, RAW_DIR, ensure_output_dirs


CITY_ALIASES = {
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "bengaluru": "Bengaluru",
    "bombay": "Mumbai",
    "mumbai": "Mumbai",
    "gurgaon": "Gurugram",
    "gurugram": "Gurugram",
    "hyd": "Hyderabad",
    "hyderabad": "Hyderabad",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "pune": "Pune",
    "chennai": "Chennai",
    "kolkata": "Kolkata",
}


def canonical_city(values: pd.Series) -> pd.Series:
    """Standardize the source's case and spelling variants deterministically."""
    normalized = values.astype("string").str.strip().str.casefold()
    return normalized.map(CITY_ALIASES).fillna(normalized.str.title())


def as_bool(values: pd.Series) -> pd.Series:
    return values.astype("string").str.strip().str.casefold().eq("true")


def parse_to_ist(values: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Z timestamps are UTC; naive source timestamps are already in IST."""
    text = values.astype("string").str.strip()
    utc_stamped = text.str.endswith("Z", na=False)
    parsed = pd.Series(pd.NaT, index=values.index, dtype=f"datetime64[ns, {IST}]")
    parsed.loc[utc_stamped] = pd.to_datetime(
        text.loc[utc_stamped], errors="coerce", utc=True
    ).dt.tz_convert(IST)
    local = pd.to_datetime(text.loc[~utc_stamped], errors="coerce", format="mixed")
    parsed.loc[~utc_stamped] = local.dt.tz_localize(IST, ambiguous="NaT", nonexistent="NaT")
    return parsed, utc_stamped


def clean_sources(raw_dir: Path = RAW_DIR, output_dir: Path = PROCESSED_DIR) -> dict[str, object]:
    """Clean raw entities and persist audited CSV tables for the analysis layer."""
    ensure_output_dirs()
    orders = pd.read_csv(raw_dir / "orders.csv", low_memory=False)
    customers = pd.read_csv(raw_dir / "customers.csv")
    stores = pd.read_csv(raw_dir / "stores.csv")
    riders = pd.read_csv(raw_dir / "riders.csv")
    assignments = pd.read_csv(raw_dir / "experiment_assignment.csv")

    raw_order_rows = len(orders)
    orders["created_ist"], utc_stamped = parse_to_ist(orders["created_at"])
    orders["_city_title"] = orders["city"].astype("string").str.strip().str.casefold().str.title()
    orders["city"] = canonical_city(orders["city"])
    orders["status"] = orders["status"].astype("string").str.upper().str.strip()
    orders["is_test"] = as_bool(orders["is_test"])
    orders["source_priority"] = orders["source_system"].map({"app": 0, "legacy_pos": 1}).fillna(9)

    # The raw file mirrors the same event across app and legacy sources. A business
    # event is unique at order_id + status; a refund remains distinct from delivery.
    duplicate_event_rows = int(orders.duplicated(["order_id", "status"]).sum())
    orders = (
        orders.sort_values(["order_id", "status", "source_priority"], kind="stable")
        .drop_duplicates(["order_id", "status"], keep="first")
        .copy()
    )
    city_alias_rows_standardized = int(orders["city"].ne(orders["_city_title"]).sum())
    invalid_timestamps = int(orders["created_ist"].isna().sum())
    test_event_rows = int(orders["is_test"].sum())
    cancelled_event_rows = int((orders["status"].eq("CANCELLED") & ~orders["is_test"]).sum())
    orders = orders.loc[orders["created_ist"].notna() & ~orders["is_test"]].copy()

    deliveries = orders.loc[orders["status"].eq("DELIVERED")].copy()
    refunds = orders.loc[orders["status"].eq("REFUNDED")].copy()
    refunds["parent_order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
    refund_matches = refunds["parent_order_id"].isin(deliveries["order_id"])

    customers["city"] = canonical_city(customers["city"])
    stores["city"] = canonical_city(stores["city"])
    stores["night_enabled"] = as_bool(stores["night_enabled"])
    riders["city"] = canonical_city(riders["city"])
    assignments["customer_id"] = assignments["customer_id"].astype("string")
    assignments["experiment_group"] = assignments["experiment_group"].astype("string").str.strip()
    if assignments["customer_id"].duplicated().any():
        raise ValueError("Experiment assignments must be unique by customer_id.")
    if not refunds["gmv"].lt(0).all():
        raise ValueError("Refund records must have negative GMV.")

    for frame in (orders, deliveries, refunds):
        frame["created_ist"] = frame["created_ist"].dt.strftime("%Y-%m-%dT%H:%M:%S%z")
        frame.drop(columns="_city_title", inplace=True)
    orders.to_csv(output_dir / "order_events_clean.csv", index=False)
    deliveries.to_csv(output_dir / "deliveries_clean.csv", index=False)
    refunds.to_csv(output_dir / "refunds_clean.csv", index=False)
    customers.to_csv(output_dir / "customers_clean.csv", index=False)
    stores.to_csv(output_dir / "stores_clean.csv", index=False)
    riders.to_csv(output_dir / "riders_clean.csv", index=False)
    assignments.to_csv(output_dir / "experiment_assignment_clean.csv", index=False)

    audit: dict[str, object] = {
        "raw_order_rows": raw_order_rows,
        "duplicate_event_rows_removed": duplicate_event_rows,
        "events_after_duplicate_removal": int(raw_order_rows - duplicate_event_rows),
        "utc_stamped_raw_rows": int(utc_stamped.sum()),
        "city_alias_rows_standardized": city_alias_rows_standardized,
        "invalid_timestamp_rows_removed": invalid_timestamps,
        "test_event_rows_removed": test_event_rows,
        "cancelled_event_rows_excluded_from_delivery_metrics": cancelled_event_rows,
        "clean_event_rows": int(len(orders)),
        "clean_delivered_orders": int(len(deliveries)),
        "clean_refund_events": int(len(refunds)),
        "unmatched_refund_events": int((~refund_matches).sum()),
        "unique_assignment_check": True,
        "night_enabled_stores": int(stores["night_enabled"].sum()),
        "stores": int(len(stores)),
    }
    (output_dir / "data_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return audit


if __name__ == "__main__":
    print(json.dumps(clean_sources(), indent=2))
