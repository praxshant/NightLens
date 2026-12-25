"""Exploratory store-level DiD for the night-delivery launch decision."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from src.config import PROCESSED_DIR, REPORTS_DIR


def wild_cluster_p_value(frame: pd.DataFrame, coefficient: str, iterations: int = 499) -> float:
    """Rademacher wild-cluster bootstrap under the no-launch-effect null."""
    restricted = smf.ols("cm_loaded ~ C(store_id) + C(week_start)", data=frame).fit()
    full_formula = "cm_loaded ~ C(store_id) + C(week_start) + night_store:post"
    observed = smf.ols(full_formula, data=frame).fit().params[coefficient]
    rng = np.random.default_rng(20261225)
    bootstrapped: list[float] = []
    for _ in range(iterations):
        signs = pd.Series(rng.choice([-1, 1], size=frame["store_id"].nunique()), index=frame["store_id"].unique())
        boot = frame.copy()
        boot["cm_boot"] = restricted.fittedvalues + restricted.resid * boot["store_id"].map(signs)
        fit = smf.ols("cm_boot ~ C(store_id) + C(week_start) + night_store:post", data=boot).fit()
        bootstrapped.append(float(fit.params[coefficient]))
    exceedances = int((np.abs(bootstrapped) >= abs(observed)).sum())
    return float((exceedances + 1) / (iterations + 1))


def run_launch_did() -> dict[str, object]:
    frame = pd.read_csv(PROCESSED_DIR / "store_week.csv")
    frame["night_store"] = frame["night_enabled"].astype("string").str.casefold().eq("true").astype(int)
    frame["post"] = frame["post"].astype("string").str.casefold().eq("true").astype(int)
    formula = "cm_loaded ~ C(store_id) + C(week_start) + night_store:post"
    model = smf.ols(formula, data=frame).fit(cov_type="cluster", cov_kwds={"groups": frame["store_id"]})
    term = "night_store:post"
    interval = model.conf_int().loc[term]
    bootstrap_p = wild_cluster_p_value(frame, term)

    # Transparent event contrast: treated-minus-control weekly CM, indexed to the
    # final pre-launch week. This is descriptive, not a proof of parallel trends.
    weekly = frame.groupby(["week_start", "night_store"], as_index=False)["cm_loaded"].mean()
    pivot = weekly.pivot(index="week_start", columns="night_store", values="cm_loaded").rename(columns={0: "control", 1: "night_enabled"})
    pivot["relative_week"] = ((pd.to_datetime(pivot.index) - pd.Timestamp("2026-09-28")).days // 7).astype(int)
    pivot["difference"] = pivot["night_enabled"] - pivot["control"]
    baseline = float(pivot.loc[pivot["relative_week"].eq(-1), "difference"].iloc[0])
    pivot["effect_vs_last_pre_week"] = pivot["difference"] - baseline
    event = pivot.reset_index()

    store_hour = pd.read_csv(PROCESSED_DIR / "store_hour_pnl.csv")
    total_night_cm = float(store_hour["contribution_margin"].sum())
    total_night_orders = int(store_hour["orders"].sum())
    result = {
        "stores": int(frame["store_id"].nunique()),
        "weeks": int(frame["week_start"].nunique()),
        "did_cm_loaded_per_store_week": float(model.params[term]),
        "cluster_ci_lower": float(interval.iloc[0]),
        "cluster_ci_upper": float(interval.iloc[1]),
        "cluster_p_value": float(model.pvalues[term]),
        "wild_cluster_bootstrap_p_value": bootstrap_p,
        "post_launch_night_cm": total_night_cm,
        "post_launch_night_orders": total_night_orders,
        "night_decision": "not_viable_in_observed_window" if total_night_cm < 0 else "viable_in_observed_window",
    }
    (REPORTS_DIR / "launch_did_results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    event.to_csv(REPORTS_DIR / "launch_event_contrast.csv", index=False)
    report = f"""# Night-launch decision: exploratory store-level DiD

## Observed operating result

Post-launch night contribution margin, after variable costs, refund-margin reversal, and every enabled store-night fixed cost, was **INR {total_night_cm:,.2f}** across **{total_night_orders:,}** night orders. Under the stated decision rule, night delivery was **{result['night_decision'].replace('_', ' ')}** in this observed window.

## Quasi-experimental context

The store-week DiD estimates the `night-enabled store x post-launch` difference in all-day fully loaded contribution margin with store and calendar-week fixed effects.

- Estimated difference: **INR {model.params[term]:,.2f} per store-week**.
- Store-clustered 95% CI: **INR {interval.iloc[0]:,.2f} to INR {interval.iloc[1]:,.2f}**; p={model.pvalues[term]:.3g}.
- Rademacher wild-cluster bootstrap p-value (499 draws): **{bootstrap_p:.3f}**.

This is exploratory rather than definitive causal proof: stores were not randomized, there are only 28 store clusters, demand may redistribute between nearby stores, and Dussehra/Diwali occur in the short observation window. `launch_event_contrast.csv` provides the transparent weekly contrast for visual inspection; do not use it to assert parallel trends mechanically.
"""
    (REPORTS_DIR / "launch_did_analysis.md").write_text(report, encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(run_launch_did(), indent=2))
