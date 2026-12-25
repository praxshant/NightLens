"""Reproducible analysis for the Zippto Night Owl business case."""
from __future__ import annotations

from pathlib import Path
import json
import math

import pandas as pd
from scipy.stats import t, ttest_ind


ROOT = Path(__file__).parent
DATA = ROOT / "dataset"
OUTPUT = ROOT / "night_owl_analysis.md"
IST = "Asia/Kolkata"
LAUNCH = pd.Timestamp("2026-09-28 00:00:00", tz=IST)


def canonical_city(series: pd.Series) -> pd.Series:
    """Normalize whitespace/case and the known India city aliases."""
    keys = series.astype("string").str.strip().str.casefold()
    mapping = {
        "bangalore": "Bengaluru",
        "blr": "Bengaluru",
        "bengaluru": "Bengaluru",
        "mumbai": "Mumbai",
        "bombay": "Mumbai",
        "gurgaon": "Gurugram",
        "gurugram": "Gurugram",
        "delhi": "Delhi",
        "new delhi": "Delhi",
        "hyderabad": "Hyderabad",
        "hyd": "Hyderabad",
        "pune": "Pune",
        "chennai": "Chennai",
        "kolkata": "Kolkata",
    }
    return keys.map(mapping).fillna(keys.str.title())


def parse_to_ist(values: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Parse Z-suffixed timestamps as UTC and unzoned timestamps as IST."""
    text = values.astype("string").str.strip()
    utc_stamped = text.str.endswith("Z", na=False)
    result = pd.Series(pd.NaT, index=values.index, dtype=f"datetime64[ns, {IST}]")
    result.loc[utc_stamped] = pd.to_datetime(
        text.loc[utc_stamped], errors="coerce", utc=True
    ).dt.tz_convert(IST)
    local = pd.to_datetime(text.loc[~utc_stamped], errors="coerce", format="mixed")
    result.loc[~utc_stamped] = local.dt.tz_localize(IST, ambiguous="NaT", nonexistent="NaT")
    return result, utc_stamped


def money(value: float) -> str:
    return f"INR {value:,.2f}"


def percent(value: float) -> str:
    return f"{value:.2f}%"


def main() -> None:
    orders = pd.read_csv(DATA / "orders.csv", low_memory=False)
    stores = pd.read_csv(DATA / "stores.csv")
    assignments = pd.read_csv(DATA / "experiment_assignment.csv")
    rider_costs = pd.read_csv(DATA / "cost_rider_by_hour.csv")
    costs = json.loads((DATA / "cost_sheet.json").read_text(encoding="utf-8"))

    raw_rows = len(orders)
    orders["created_ist"], utc_stamped = parse_to_ist(orders["created_at"])
    utc_raw_rows = int(utc_stamped.sum())
    orders["city"] = canonical_city(orders["city"])
    orders["is_test"] = orders["is_test"].astype("string").str.casefold().eq("true")
    orders["status"] = orders["status"].astype("string").str.upper().str.strip()
    # A source-system mirror has the same business event but differs in timestamp
    # representation and sometimes city spelling. One order/status is one event;
    # a delivered and a refunded row with the same order_id are both retained.
    duplicate_rows = int(orders.duplicated(["order_id", "status"]).sum())
    orders = (
        orders.sort_values(["order_id", "status", "source_system"], kind="stable")
        .drop_duplicates(["order_id", "status"], keep="first")
        .copy()
    )
    clean = orders.loc[~orders["is_test"] & orders["created_ist"].notna()].copy()
    delivered = clean.loc[clean["status"].eq("DELIVERED")].copy()
    refunds = clean.loc[clean["status"].eq("REFUNDED")].copy()
    delivered["period"] = delivered["created_ist"].ge(LAUNCH)
    delivered["day_part"] = delivered["created_ist"].dt.hour.lt(4).map({True: "night", False: "day"})

    # Refund rows carry financial amounts but the delivered row is authoritative for
    # city, launch eligibility, and night/day classification.
    context = delivered[["order_id", "city", "store_id", "created_ist", "period", "day_part"]].copy()
    if context["order_id"].duplicated().any():
        raise ValueError("Delivered order_id is not unique after exact-row deduplication.")
    # Refund events encode the linked original ID as, for example, O0123456-R.
    refunds["original_order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
    refunds = refunds.merge(
        context,
        left_on="original_order_id",
        right_on="order_id",
        how="left",
        suffixes=("_refund", ""),
        validate="many_to_one",
    )
    unmatched_refunds = int(refunds["city"].isna().sum())
    refunds["refund_amount"] = refunds["gmv"].abs()

    since = delivered.loc[delivered["period"]].copy()
    since_refunds = refunds.loc[refunds["period"].eq(True)].copy()
    delivered_count = len(delivered)

    # Q2: Net GMV by the original delivered order's city.
    city_gmv = since.groupby("city", as_index=True)["gmv"].sum().rename("gross_gmv")
    city_refunds = since_refunds.groupby("city", as_index=True)["refund_amount"].sum().rename("refunds")
    net_gmv = pd.concat([city_gmv, city_refunds], axis=1).fillna(0)
    net_gmv["net_gmv"] = net_gmv["gross_gmv"] - net_gmv["refunds"]
    net_gmv = net_gmv.sort_values("net_gmv", ascending=False)

    # Q6/Q7: contribution margin. Refunds are excluded because the stated formula
    # is for delivered-order net revenue and does not specify refund reversal rules.
    rider_cost_by_hour = rider_costs.set_index("hour")["rider_cost_per_order"]
    since["rider_cost"] = since["created_ist"].dt.hour.map(rider_cost_by_hour)
    if since["rider_cost"].isna().any():
        raise ValueError("Missing rider cost for one or more order hours.")
    since["pre_store_cm"] = (
        costs["gross_margin_on_goods"] * (since["gmv"] - since["discount"])
        + since["delivery_fee"]
        - since["rider_cost"]
        - costs["packaging_cost_per_order"]
    )
    stores["city"] = canonical_city(stores["city"])
    stores["night_enabled"] = stores["night_enabled"].astype("string").str.casefold().eq("true")
    enabled_stores_by_city = stores.loc[stores["night_enabled"]].groupby("city").size()
    analysis_end_date = since["created_ist"].max().date()
    launch_date = LAUNCH.date()
    nights_in_scope = (analysis_end_date - launch_date).days + 1
    night_store_cost_by_city = (
        enabled_stores_by_city * nights_in_scope * costs["night_store_cost_per_store_per_night_inr"]
    )
    cm_by_part = since.groupby("day_part").agg(orders=("order_id", "size"), pre_store_cm=("pre_store_cm", "sum"))
    cm_by_part["night_store_cost"] = 0.0
    cm_by_part.loc["night", "night_store_cost"] = float(night_store_cost_by_city.sum())
    cm_by_part["contribution_margin"] = cm_by_part["pre_store_cm"] - cm_by_part["night_store_cost"]
    cm_by_part["cm_per_order"] = cm_by_part["contribution_margin"] / cm_by_part["orders"]

    night_city = since.loc[since["day_part"].eq("night")].groupby("city").agg(
        orders=("order_id", "size"), pre_store_cm=("pre_store_cm", "sum")
    )
    night_city["night_store_cost"] = night_store_cost_by_city.reindex(night_city.index, fill_value=0.0)
    night_city["contribution_margin"] = night_city["pre_store_cm"] - night_city["night_store_cost"]
    night_city["cm_per_order"] = night_city["contribution_margin"] / night_city["orders"]
    worst_city = night_city.sort_values("cm_per_order").iloc[0]
    worst_city_name = night_city.sort_values("cm_per_order").index[0]

    # Q12: assigned users, including those with zero post-launch night orders.
    assignments["experiment_group"] = assignments["experiment_group"].astype("string").str.strip()
    assignments["customer_id"] = assignments["customer_id"].astype("string")
    if assignments["customer_id"].duplicated().any():
        raise ValueError("Experiment assignments are not one row per customer.")
    night_counts = since.loc[since["day_part"].eq("night")].groupby("customer_id").size().rename("night_orders")
    experiment = assignments.join(night_counts, on="customer_id").fillna({"night_orders": 0})
    experiment_summary = experiment.groupby("experiment_group").agg(
        assigned_users=("customer_id", "size"), night_orders=("night_orders", "sum")
    )
    experiment_summary["night_orders_per_assigned_user"] = (
        experiment_summary["night_orders"] / experiment_summary["assigned_users"]
    )
    free_rate = experiment_summary.loc["free_delivery", "night_orders_per_assigned_user"]
    control_rate = experiment_summary.loc["control", "night_orders_per_assigned_user"]
    experiment_lift = (free_rate / control_rate - 1) * 100
    free_counts = experiment.loc[experiment["experiment_group"].eq("free_delivery"), "night_orders"]
    control_counts = experiment.loc[experiment["experiment_group"].eq("control"), "night_orders"]
    mean_difference = free_counts.mean() - control_counts.mean()
    variance_term = free_counts.var(ddof=1) / len(free_counts) + control_counts.var(ddof=1) / len(control_counts)
    standard_error = math.sqrt(variance_term)
    welch_df = variance_term**2 / (
        (free_counts.var(ddof=1) / len(free_counts)) ** 2 / (len(free_counts) - 1)
        + (control_counts.var(ddof=1) / len(control_counts)) ** 2 / (len(control_counts) - 1)
    )
    ci_margin = t.ppf(0.975, welch_df) * standard_error
    test = ttest_ind(free_counts, control_counts, equal_var=False)
    incremental_orders = mean_difference * len(free_counts)

    # Q3-5, Q8-9.
    q3_night_share = len(since.loc[since["day_part"].eq("night")]) / len(since) * 100
    aov = since.groupby("day_part")["gmv"].mean()
    on_time = since.assign(on_time=since["delivered_minutes"].le(since["promised_minutes"])).groupby("day_part")["on_time"].mean() * 100
    night_repeat = since.loc[since["day_part"].eq("night")].groupby("customer_id").size()
    q8_repeat_rate = (night_repeat.ge(2).mean() * 100) if len(night_repeat) else float("nan")
    gross_by_part = since.groupby("day_part")["gmv"].sum()
    refunds_by_part = since_refunds.groupby("day_part")["refund_amount"].sum()
    refund_rate = refunds_by_part.reindex(gross_by_part.index, fill_value=0) / gross_by_part * 100

    city_lines = "\n".join(
        f"| {rank} | {city} | {money(row.gross_gmv)} | {money(row.refunds)} | {money(row.net_gmv)} |"
        for rank, (city, row) in enumerate(net_gmv.iterrows(), start=1)
    )
    part_lines = "\n".join(
        f"| {part.title()} | {int(cm_by_part.loc[part, 'orders']):,} | {money(cm_by_part.loc[part, 'contribution_margin'])} | {money(cm_by_part.loc[part, 'cm_per_order'])} |"
        for part in ["night", "day"]
    )
    experiment_lines = "\n".join(
        f"| {group} | {int(row.assigned_users):,} | {int(row.night_orders):,} | {row.night_orders_per_assigned_user:.4f} |"
        for group, row in experiment_summary.sort_index().iterrows()
    )

    report = f"""# Zippto Night Owl dataset analysis

## Scope and data-quality checks

- Raw order rows: **{raw_rows:,}**
- Duplicate raw order/status rows removed: **{duplicate_rows:,}**
- Raw timestamps explicitly stamped UTC: **{utc_raw_rows:,}**
- Clean delivered orders (all 16 weeks): **{delivered_count:,}**
- Analysis window: launch at {LAUNCH.strftime('%Y-%m-%d %H:%M %Z')} through {analysis_end_date}; {nights_in_scope} calendar nights.
- Refund rows not matched to a delivered order after cleaning: **{unmatched_refunds:,}**.

Cleaning used business-event deduplication (`order_id` + `status`), removed test rows, normalized city aliases, treated Z-suffixed timestamps as UTC and unzoned values as IST, and kept only delivered rows as orders. This collapses mirrored app/legacy records while retaining each refund as a distinct event. Refunds were matched to their delivered order to inherit city and night/day classification.

## Answers

| # | Business question | Answer | Reproducible calculation |
|---:|---|---|---|
| 1 | Delivered orders after cleaning | **{delivered_count:,}** | `clean: dedupe order_id + status; exclude tests; status = DELIVERED` |
| 2 | Net GMV by city since launch | Ranked below | `sum(delivered gmv) - sum(abs(refund gmv))`, grouped by original-order city |
| 3 | Night-order share since launch | **{percent(q3_night_share)}** | `night delivered orders / all delivered orders` |
| 4 | AOV: night vs day | Night **{money(aov['night'])}**; day **{money(aov['day'])}** | `mean(gmv)` by IST hour (00:00-03:59 vs all other hours) |
| 5 | On-time %: night vs day | Night **{percent(on_time['night'])}**; day **{percent(on_time['day'])}** | `delivered_minutes <= promised_minutes`, averaged by day part |
| 6 | Contribution margin per order: night vs day | Night **{money(cm_by_part.loc['night', 'cm_per_order'])}**; day **{money(cm_by_part.loc['day', 'cm_per_order'])}** | Cost-sheet formula; night cost includes every enabled store-night |
| 7 | Most-negative city CM per night order | **{worst_city_name}: {money(worst_city.cm_per_order)}** | City night CM divided by city night orders; every enabled store-night included |
| 8 | Night repeat rate | **{percent(q8_repeat_rate)}** | `customers with >=2 post-launch night orders / customers with >=1` |
| 9 | Refund rate: night vs day | Night **{percent(refund_rate['night'])}**; day **{percent(refund_rate['day'])}** | `abs(refund gmv) / delivered gmv`, assigned to original order's day part |
| 10 | Duplicate order rows removed | **{duplicate_rows:,}** | Duplicate `order_id` + `status` raw-record count before deduplication |
| 11 | Raw rows stamped UTC | **{utc_raw_rows:,}** | `created_at` ends with `Z` |
| 12 | Experiment night orders per assigned user | Free delivery **{free_rate:.4f}**; control **{control_rate:.4f}**; lift **{percent(experiment_lift)}** | Post-launch night delivered orders / all assigned users, including zero-order users |

### Q2: net GMV since launch

| Rank | City | Delivered GMV | Refunds | Net GMV |
|---:|---|---:|---:|---:|
{city_lines}

### Q6: contribution margin detail

| Day part | Delivered orders | Contribution margin | CM per order |
|---|---:|---:|---:|
{part_lines}

Formula per delivered order before night-store overhead: `22% * (GMV - discount) + delivery_fee - rider_cost_for_IST_hour - INR 7 packaging`. Night CM additionally subtracts `INR 2,300 * enabled stores * {nights_in_scope} nights`, including store-nights with no orders. Refunds are not reversed in Q6 because the provided contribution-margin formula defines revenue for delivered orders but gives no refund-reversal rule.

### Q12: experiment detail

| Experiment group | Assigned users | Night orders | Night orders per assigned user |
|---|---:|---:|---:|
{experiment_lines}

## Decision interpretation

The free-delivery group placed an estimated **{incremental_orders:,.0f}** more night orders than it would have at the control group's rate. The difference is **{mean_difference:.4f} orders per assigned user** (95% CI: **{mean_difference - ci_margin:.4f} to {mean_difference + ci_margin:.4f}**; Welch p-value **{test.pvalue:.3g}**). This is strong evidence of a real usage lift if the assignment was randomized and groups were comparable before launch.

However, night contribution is **negative**, with **{worst_city_name}** worst at **{money(worst_city.cm_per_order)}** per order. Do not scale free delivery unchanged: first test a minimum basket, targeted cities/hours, or a smaller subsidy, and require incremental contribution margin to be non-negative. The strong **{percent(q8_repeat_rate)}** night repeat rate and better night on-time rate are encouraging retention and service-quality signals, but they do not offset the fixed night-store cost by themselves.

## Reproduction

Run `python analyze_night_owl.py` from the project root. The analysis script contains every transformation and calculation used here; it never modifies the supplied raw files.
"""
    OUTPUT.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
