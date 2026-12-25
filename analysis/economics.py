"""Store-hour unit economics and break-even thresholds for NightLens."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src.config import PROCESSED_DIR, REPORTS_DIR


def _break_even(frame: pd.DataFrame, levels: list[str]) -> pd.DataFrame:
    grouped = frame.groupby(levels, as_index=False).agg(
        store_hours=("hour_ist", "size"), orders=("orders", "sum"), gmv=("gmv", "sum"),
        variable_cm=("variable_cm", "sum"), fixed_cost=("allocated_fixed_cost", "sum"), contribution_margin=("contribution_margin", "sum")
    )
    grouped["orders_per_store_hour"] = grouped["orders"] / grouped["store_hours"]
    grouped["variable_cm_per_order"] = np.where(grouped["orders"].gt(0), grouped["variable_cm"] / grouped["orders"], np.nan)
    grouped["break_even_orders_per_store_hour"] = np.where(
        grouped["variable_cm_per_order"].gt(0),
        (grouped["fixed_cost"] / grouped["store_hours"]) / grouped["variable_cm_per_order"],
        np.nan,
    )
    grouped["additional_orders_per_store_hour"] = (
        grouped["break_even_orders_per_store_hour"] - grouped["orders_per_store_hour"]
    ).clip(lower=0)
    # A one-rupee delivery-fee change moves CM by one rupee per observed order.
    grouped["break_even_fee_uplift_per_order"] = np.where(
        grouped["orders"].gt(0), (-grouped["contribution_margin"] / grouped["orders"]).clip(lower=0), np.nan
    )
    # Approximation: incremental basket GMV earns the observed 22% product margin.
    grouped["break_even_aov_uplift"] = np.where(
        grouped["orders"].gt(0), (-grouped["contribution_margin"] / (0.22 * grouped["orders"])).clip(lower=0), np.nan
    )
    return grouped.sort_values("contribution_margin")


def run_economics() -> dict[str, object]:
    hourly = pd.read_csv(PROCESSED_DIR / "store_hour_pnl.csv")
    city_hour = _break_even(hourly, ["city", "hour_ist"])
    store_hour = _break_even(hourly, ["store_id", "city", "hour_ist"])
    city = _break_even(hourly, ["city"])
    city_hour.to_csv(REPORTS_DIR / "break_even_city_hour.csv", index=False)
    store_hour.to_csv(REPORTS_DIR / "break_even_store_hour.csv", index=False)
    city.to_csv(REPORTS_DIR / "break_even_city.csv", index=False)

    overall = _break_even(hourly.assign(scope="all"), ["scope"]).iloc[0]
    best_hour = city_hour.sort_values("contribution_margin", ascending=False).iloc[0]
    worst_hour = city_hour.iloc[0]
    results = {
        "night_orders": int(overall.orders),
        "night_contribution_margin": float(overall.contribution_margin),
        "orders_per_store_hour": float(overall.orders_per_store_hour),
        "break_even_orders_per_store_hour": float(overall.break_even_orders_per_store_hour),
        "additional_orders_per_store_hour": float(overall.additional_orders_per_store_hour),
        "break_even_fee_uplift_per_order": float(overall.break_even_fee_uplift_per_order),
        "break_even_aov_uplift": float(overall.break_even_aov_uplift),
        "best_city_hour": {"city": str(best_hour.city), "hour_ist": int(best_hour.hour_ist), "cm": float(best_hour.contribution_margin)},
        "worst_city_hour": {"city": str(worst_hour.city), "hour_ist": int(worst_hour.hour_ist), "cm": float(worst_hour.contribution_margin)},
    }
    (REPORTS_DIR / "economics_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    report = f"""# Store-hour profitability and break-even analysis

## Observed night operation

- Observed night contribution margin: **INR {overall.contribution_margin:,.2f}** across **{int(overall.orders):,}** orders.
- Observed order density: **{overall.orders_per_store_hour:.2f} orders per enabled store-hour**.
- Break-even density: **{overall.break_even_orders_per_store_hour:.2f} orders per enabled store-hour**.
- Gap: **{overall.additional_orders_per_store_hour:.2f} additional orders per store-hour**, holding variable margin constant.

At the observed mix, the operation would need either a **INR {overall.break_even_fee_uplift_per_order:.2f}** delivery-fee increase per night order or a directional **INR {overall.break_even_aov_uplift:.2f}** AOV increase per night order to reach break-even. The latter assumes each extra rupee of basket value earns the supplied 22% product margin and does not change demand.

## Decision-safe interpretation

`break_even_store_hour.csv` measures **orders per store-hour**, never rider-hour; rider shift hours and utilization are not in the data. Fixed cost is allocated evenly across 00:00-03:59 only as an explicit reporting assumption. It does not imply that closing a single hour saves a quarter of the nightly store cost. The simulator must label fee, elasticity, redistribution, and cost-saving inputs as assumptions.
"""
    (REPORTS_DIR / "economics_analysis.md").write_text(report, encoding="utf-8")
    return results


if __name__ == "__main__":
    print(json.dumps(run_economics(), indent=2))
