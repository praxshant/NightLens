"""Build decision-ready order, store, and customer marts from cleaned sources."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import IST, LAUNCH_TS, PROCESSED_DIR, RAW_DIR, REPORTS_DIR, ensure_output_dirs


LAUNCH = pd.Timestamp(LAUNCH_TS, tz=IST)


def read_timestamped_csv(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    if "created_ist" in frame:
        frame["created_ist"] = pd.to_datetime(frame["created_ist"], utc=True).dt.tz_convert(IST)
    return frame


def money(value: float) -> str:
    return f"INR {value:,.2f}"


def pct(value: float) -> str:
    return f"{value:.2f}%"


def _home_store(pre_orders: pd.DataFrame) -> pd.DataFrame:
    """Use the most-used pre-period store as a fixed, pre-treatment home store."""
    counts = pre_orders.groupby(["customer_id", "store_id"], as_index=False).size()
    counts = counts.sort_values(["customer_id", "size", "store_id"], ascending=[True, False, True])
    return counts.drop_duplicates("customer_id")[["customer_id", "store_id"]].rename(columns={"store_id": "home_store_id"})


def _write_questions(
    deliveries: pd.DataFrame,
    refunds: pd.DataFrame,
    assignments: pd.DataFrame,
    night_calendar: pd.DataFrame,
    audit: dict[str, object],
) -> dict[str, float | int | str]:
    query = lambda number, slug: f"[`q{number:02d}_{slug}.sql`](../sql/questions/q{number:02d}_{slug}.sql)"
    post = deliveries.loc[deliveries["is_post_launch"]].copy()
    post_refunds = refunds.loc[refunds["is_post_launch"]].copy()
    city_gmv = post.groupby("city")["gmv"].sum().rename("gross_gmv")
    city_refunds = post_refunds.groupby("city")["refund_amount"].sum().rename("refunds")
    net_gmv = pd.concat([city_gmv, city_refunds], axis=1).fillna(0)
    net_gmv["net_gmv"] = net_gmv["gross_gmv"] - net_gmv["refunds"]
    net_gmv = net_gmv.sort_values("net_gmv", ascending=False)

    q3 = 100 * post["is_night"].mean()
    aov = post.groupby("day_part")["gmv"].mean()
    on_time = 100 * post.groupby("day_part")["on_time"].mean()
    night_post = post.loc[post["is_night"]]
    repeats = night_post.groupby("customer_id").size()
    q8 = 100 * repeats.ge(2).mean()
    gross_by_part = post.groupby("day_part")["gmv"].sum()
    refund_by_part = post_refunds.groupby("day_part")["refund_amount"].sum()
    refund_rate = 100 * refund_by_part.reindex(gross_by_part.index, fill_value=0) / gross_by_part

    # The competition's Q6 formula says delivered-order revenue, not a refund
    # reversal. Keep it separate from the fully loaded decision metric.
    day_cm = post.loc[~post["is_night"], "cm_before_refund"].sum()
    night_variable_cm = post.loc[post["is_night"], "cm_before_refund"].sum()
    night_fixed_cost = night_calendar["fixed_night_store_cost"].sum()
    night_cm = night_variable_cm - night_fixed_cost
    cm = pd.DataFrame(
        {
            "orders": [int(post["is_night"].sum()), int((~post["is_night"]).sum())],
            "contribution_margin": [night_cm, day_cm],
        },
        index=["night", "day"],
    )
    cm["cm_per_order"] = cm["contribution_margin"] / cm["orders"]
    night_city = night_post.groupby("city").agg(orders=("order_id", "size"), variable_cm=("cm_before_refund", "sum"))
    city_fixed = night_calendar.groupby("city")["fixed_night_store_cost"].sum()
    night_city["fixed_cost"] = city_fixed.reindex(night_city.index, fill_value=0)
    night_city["cm_per_order"] = (night_city["variable_cm"] - night_city["fixed_cost"]) / night_city["orders"]
    worst_city = night_city.sort_values("cm_per_order").iloc[0]
    worst_city_name = night_city.sort_values("cm_per_order").index[0]

    assigned = assignments.copy()
    night_counts = night_post.groupby("customer_id").size().rename("night_orders")
    assigned = assigned.join(night_counts, on="customer_id").fillna({"night_orders": 0})
    experiment = assigned.groupby("experiment_group").agg(
        assigned_users=("customer_id", "size"), night_orders=("night_orders", "sum")
    )
    experiment["orders_per_assigned_user"] = experiment["night_orders"] / experiment["assigned_users"]
    free_rate = float(experiment.loc["free_delivery", "orders_per_assigned_user"])
    control_rate = float(experiment.loc["control", "orders_per_assigned_user"])
    lift = 100 * (free_rate / control_rate - 1)

    city_lines = "\n".join(
        f"| {rank} | {city} | {money(row.gross_gmv)} | {money(row.refunds)} | {money(row.net_gmv)} |"
        for rank, (city, row) in enumerate(net_gmv.iterrows(), start=1)
    )
    report = f"""# Verified answers to the 12 business questions

All answers use the cleaned pipeline: source-mirror duplicates are collapsed by `order_id + status`, test events are excluded, city aliases are standardized, Z timestamps are converted from UTC to IST, and refunds are linked through the parent ID before the `-R` suffix.

| # | Question | Answer | Calculation / executable query |
|---:|---|---|---|
| 1 | Delivered orders after cleaning | **{len(deliveries):,}** | {query(1, 'delivered_orders')} |
| 2 | Net GMV by city since launch | Ranked below | {query(2, 'net_gmv_by_city')} |
| 3 | Night-order share | **{pct(q3)}** | {query(3, 'night_order_share')} |
| 4 | AOV: night vs day | Night **{money(aov['night'])}**; day **{money(aov['day'])}** | {query(4, 'aov_by_day_part')} |
| 5 | On-time %: night vs day | Night **{pct(on_time['night'])}**; day **{pct(on_time['day'])}** | {query(5, 'on_time_by_day_part')} |
| 6 | CM per order: night vs day | Night **{money(cm.loc['night', 'cm_per_order'])}**; day **{money(cm.loc['day', 'cm_per_order'])}** | {query(6, 'cm_per_order')} |
| 7 | Most-negative night CM per order | **{worst_city_name}: {money(worst_city.cm_per_order)}** | {query(7, 'worst_city_night_cm')} |
| 8 | Night repeat rate | **{pct(q8)}** | {query(8, 'night_repeat_rate')} |
| 9 | Refund rate: night vs day | Night **{pct(refund_rate['night'])}**; day **{pct(refund_rate['day'])}** | {query(9, 'refund_rate_by_day_part')} |
| 10 | Duplicate order rows removed | **{int(audit['duplicate_event_rows_removed']):,}** | {query(10, 'duplicate_events_removed')} |
| 11 | Raw UTC-stamped rows | **{int(audit['utc_stamped_raw_rows']):,}** | {query(11, 'utc_timestamped_rows')} |
| 12 | Night orders per assigned user | Free delivery **{free_rate:.4f}**; control **{control_rate:.4f}**; lift **{pct(lift)}** | {query(12, 'experiment_night_orders')} |

## Q2: net GMV by city

| Rank | City | Delivered GMV | Refunds | Net GMV |
|---:|---|---:|---:|---:|
{city_lines}

## Q6 assumptions

`CM before fixed cost = 22% * (GMV - discount) + delivery fee - rider cost by IST hour - INR 7 packaging`.
Every night-enabled store receives INR 2,300 for each post-launch calendar night, including nights without orders. The supplied Q6 formula does not prescribe a refund-reversal treatment, so Q6 is shown before refund reversal; the dashboard's decision metric separately includes a documented refund-margin reversal.

Run `python -m sql.run_answers` after rebuilding the marts to execute all twelve linked queries in SQLite and regenerate `reports/sql_query_results.md`.
"""
    (REPORTS_DIR / "12_business_questions.md").write_text(report, encoding="utf-8")
    return {
        "delivered_orders": int(len(deliveries)),
        "night_order_share_pct": float(q3),
        "night_cm_per_order": float(cm.loc["night", "cm_per_order"]),
        "day_cm_per_order": float(cm.loc["day", "cm_per_order"]),
        "worst_night_city": str(worst_city_name),
        "worst_city_night_cm_per_order": float(worst_city.cm_per_order),
        "free_delivery_night_order_lift_pct": float(lift),
    }


def build_marts() -> dict[str, object]:
    ensure_output_dirs()
    deliveries = read_timestamped_csv(PROCESSED_DIR / "deliveries_clean.csv")
    refunds = read_timestamped_csv(PROCESSED_DIR / "refunds_clean.csv")
    stores = pd.read_csv(PROCESSED_DIR / "stores_clean.csv")
    customers = pd.read_csv(PROCESSED_DIR / "customers_clean.csv")
    assignments = pd.read_csv(PROCESSED_DIR / "experiment_assignment_clean.csv")
    audit = json.loads((PROCESSED_DIR / "data_audit.json").read_text(encoding="utf-8"))
    costs = json.loads((RAW_DIR / "cost_sheet.json").read_text(encoding="utf-8"))
    rider_cost = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv").set_index("hour")["rider_cost_per_order"]

    deliveries["hour_ist"] = deliveries["created_ist"].dt.hour
    deliveries["order_date"] = deliveries["created_ist"].dt.date.astype("string")
    deliveries["week_start"] = (deliveries["created_ist"].dt.normalize() - pd.to_timedelta(deliveries["created_ist"].dt.dayofweek, unit="D")).dt.strftime("%Y-%m-%d")
    deliveries["is_post_launch"] = deliveries["created_ist"].ge(LAUNCH)
    deliveries["is_night"] = deliveries["hour_ist"].lt(4)
    deliveries["day_part"] = np.where(deliveries["is_night"], "night", "day")
    deliveries["on_time"] = deliveries["delivered_minutes"].le(deliveries["promised_minutes"])
    deliveries["rider_cost"] = deliveries["hour_ist"].map(rider_cost)
    if deliveries["rider_cost"].isna().any():
        raise ValueError("Every order hour must have a rider cost.")
    deliveries["product_margin"] = costs["gross_margin_on_goods"] * (deliveries["gmv"] - deliveries["discount"])
    deliveries["cm_before_refund"] = (
        deliveries["product_margin"] + deliveries["delivery_fee"] - deliveries["rider_cost"] - costs["packaging_cost_per_order"]
    )

    context = deliveries[["order_id", "city", "store_id", "customer_id", "created_ist", "is_post_launch", "is_night", "day_part"]]
    refunds = refunds.merge(context, left_on="parent_order_id", right_on="order_id", how="left", suffixes=("_refund", ""), validate="many_to_one")
    if refunds["order_id"].isna().any():
        raise ValueError("All refunds must reconcile to a delivered parent order.")
    refunds["refund_amount"] = refunds["gmv"].abs()
    refunds["refund_margin_reversal"] = costs["gross_margin_on_goods"] * refunds["refund_amount"]
    refund_by_parent = refunds.groupby("parent_order_id", as_index=False).agg(
        refund_amount=("refund_amount", "sum"), refund_margin_reversal=("refund_margin_reversal", "sum")
    )
    deliveries = deliveries.merge(refund_by_parent, left_on="order_id", right_on="parent_order_id", how="left")
    deliveries[["refund_amount", "refund_margin_reversal"]] = deliveries[["refund_amount", "refund_margin_reversal"]].fillna(0.0)
    deliveries["cm_marginal"] = deliveries["cm_before_refund"] - deliveries["refund_margin_reversal"]

    stores["night_enabled"] = stores["night_enabled"].astype(bool)
    enabled_stores = stores.loc[stores["night_enabled"], ["store_id", "city"]].copy()
    analysis_end = deliveries.loc[deliveries["is_post_launch"], "created_ist"].max().date()
    night_dates = pd.date_range(LAUNCH.date(), analysis_end, freq="D").date.astype(str)
    calendar_index = pd.MultiIndex.from_product([enabled_stores["store_id"], night_dates], names=["store_id", "order_date"])
    night_calendar = calendar_index.to_frame(index=False).merge(enabled_stores, on="store_id", how="left")
    night_calendar["fixed_night_store_cost"] = costs["night_store_cost_per_store_per_night_inr"]
    night_counts = deliveries.loc[deliveries["is_post_launch"] & deliveries["is_night"]].groupby(["store_id", "order_date"]).size().rename("night_orders")
    night_calendar = night_calendar.join(night_counts, on=["store_id", "order_date"]).fillna({"night_orders": 0})
    night_calendar["fixed_cost_per_night_order"] = np.where(
        night_calendar["night_orders"].gt(0), night_calendar["fixed_night_store_cost"] / night_calendar["night_orders"], 0.0
    )
    deliveries = deliveries.merge(
        night_calendar[["store_id", "order_date", "fixed_cost_per_night_order"]], on=["store_id", "order_date"], how="left"
    )
    deliveries["fixed_cost_per_night_order"] = deliveries["fixed_cost_per_night_order"].fillna(0.0)
    deliveries["fixed_night_cost_allocated_to_order"] = np.where(
        deliveries["is_post_launch"] & deliveries["is_night"], deliveries["fixed_cost_per_night_order"], 0.0
    )
    deliveries["cm_loaded_order"] = deliveries["cm_marginal"] - deliveries["fixed_night_cost_allocated_to_order"]

    # Store-hour P&L explicitly uses store hours, not unavailable rider working hours.
    hours = pd.DataFrame({"hour_ist": [0, 1, 2, 3]})
    store_hour = night_calendar.merge(hours, how="cross")
    night_orders = deliveries.loc[deliveries["is_post_launch"] & deliveries["is_night"]].groupby(
        ["store_id", "order_date", "hour_ist"], as_index=False
    ).agg(orders=("order_id", "size"), gmv=("gmv", "sum"), variable_cm=("cm_marginal", "sum"), refund_amount=("refund_amount", "sum"))
    store_hour = store_hour.merge(night_orders, on=["store_id", "order_date", "hour_ist"], how="left")
    store_hour[["orders", "gmv", "variable_cm", "refund_amount"]] = store_hour[["orders", "gmv", "variable_cm", "refund_amount"]].fillna(0.0)
    # Explicit scenario assumption: divide a fixed nightly cost evenly across its four operating hours.
    store_hour["allocated_fixed_cost"] = store_hour["fixed_night_store_cost"] / 4
    store_hour["contribution_margin"] = store_hour["variable_cm"] - store_hour["allocated_fixed_cost"]

    # Customer mart: an eligible home store is fixed from pre-launch behavior only.
    pre = deliveries.loc[~deliveries["is_post_launch"]].copy()
    home_store = _home_store(pre)
    pre_metrics = pre.groupby("customer_id", as_index=False).agg(
        pre_orders=("order_id", "size"), pre_gmv=("gmv", "sum"), pre_cm=("cm_marginal", "sum")
    )
    post = deliveries.loc[deliveries["is_post_launch"]].copy()
    post_metrics = post.groupby("customer_id", as_index=False).agg(
        post_orders=("order_id", "size"), post_day_orders=("is_night", lambda s: int((~s).sum())), post_night_orders=("is_night", "sum"),
        post_gmv=("gmv", "sum"), post_marginal_cm=("cm_marginal", "sum"), post_refunds=("refund_amount", "sum")
    )
    post_night_gmv = post.loc[post["is_night"]].groupby("customer_id", as_index=False)["gmv"].sum().rename(columns={"gmv": "post_night_gmv"})
    post_metrics = post_metrics.merge(post_night_gmv, on="customer_id", how="left")
    customer_mart = assignments.merge(customers[["customer_id", "city", "signup_date"]], on="customer_id", how="left")
    customer_mart = customer_mart.merge(home_store, on="customer_id", how="left").merge(pre_metrics, on="customer_id", how="left").merge(post_metrics, on="customer_id", how="left")
    customer_mart = customer_mart.merge(stores[["store_id", "night_enabled"]], left_on="home_store_id", right_on="store_id", how="left")
    customer_mart["eligible"] = customer_mart["night_enabled"].eq(True)
    customer_mart["treatment"] = customer_mart["experiment_group"].eq("free_delivery")
    numeric = ["pre_orders", "pre_gmv", "pre_cm", "post_orders", "post_day_orders", "post_night_orders", "post_gmv", "post_night_gmv", "post_marginal_cm", "post_refunds"]
    customer_mart[numeric] = customer_mart[numeric].fillna(0.0)
    eligible_per_store = customer_mart.loc[customer_mart["eligible"]].groupby("home_store_id").size().rename("eligible_customers")
    total_fixed_by_store = night_calendar.groupby("store_id")["fixed_night_store_cost"].sum().rename("total_fixed_cost")
    customer_mart = customer_mart.join(eligible_per_store, on="home_store_id").join(total_fixed_by_store, on="home_store_id")
    customer_mart["allocated_fixed_cost"] = np.where(
        customer_mart["eligible"], customer_mart["total_fixed_cost"] / customer_mart["eligible_customers"], 0.0
    )
    customer_mart["allocated_fixed_cost"] = customer_mart["allocated_fixed_cost"].fillna(0.0)
    customer_mart["post_cm_loaded"] = customer_mart["post_marginal_cm"] - customer_mart["allocated_fixed_cost"]

    deliveries["store_id"] = deliveries["store_id"].astype("string")
    store_week = deliveries.groupby(["store_id", "week_start"], as_index=False).agg(
        orders=("order_id", "size"), gmv=("gmv", "sum"), marginal_cm=("cm_marginal", "sum")
    )
    store_week["week_start_dt"] = pd.to_datetime(store_week["week_start"])
    store_week["post"] = store_week["week_start_dt"].ge(pd.Timestamp(LAUNCH.date()).tz_localize(None))
    fixed_week = night_calendar.assign(week_start=pd.to_datetime(night_calendar["order_date"]).dt.normalize() - pd.to_timedelta(pd.to_datetime(night_calendar["order_date"]).dt.dayofweek, unit="D"))
    fixed_week["week_start"] = fixed_week["week_start"].dt.strftime("%Y-%m-%d")
    fixed_week = fixed_week.groupby(["store_id", "week_start"], as_index=False)["fixed_night_store_cost"].sum()
    store_week = store_week.merge(fixed_week, on=["store_id", "week_start"], how="left").merge(stores[["store_id", "night_enabled", "city"]], on="store_id", how="left")
    store_week["fixed_night_store_cost"] = store_week["fixed_night_store_cost"].fillna(0.0)
    store_week["cm_loaded"] = store_week["marginal_cm"] - store_week["fixed_night_store_cost"]

    summary = _write_questions(deliveries, refunds, assignments, night_calendar, audit)
    summary.update(
        {
            "post_launch_night_fixed_cost": float(night_calendar["fixed_night_store_cost"].sum()),
            "post_launch_night_orders": int((deliveries["is_post_launch"] & deliveries["is_night"]).sum()),
            "eligible_experiment_customers": int(customer_mart["eligible"].sum()),
            "analysis_end_date": str(analysis_end),
        }
    )
    (PROCESSED_DIR / "dashboard_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    for frame, name in (
        (deliveries, "orders_enriched.csv"), (refunds, "refunds_enriched.csv"), (night_calendar, "store_night_calendar.csv"),
        (store_hour, "store_hour_pnl.csv"), (customer_mart, "customer_experiment.csv"), (store_week, "store_week.csv"),
    ):
        frame.to_csv(PROCESSED_DIR / name, index=False)
    return summary


if __name__ == "__main__":
    print(json.dumps(build_marts(), indent=2))
