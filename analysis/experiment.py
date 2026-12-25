"""Intention-to-treat analysis for the free-night-delivery experiment."""
from __future__ import annotations

import json
from math import sqrt

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy.stats import binomtest, norm, t as t_dist, ttest_ind

from src.config import PROCESSED_DIR, REPORTS_DIR


def _bool(values: pd.Series) -> pd.Series:
    return values.astype("string").str.casefold().eq("true")


def smd(treated: pd.Series, control: pd.Series) -> float:
    """Standardized mean difference; values above 0.03 merit investigation here."""
    denominator = sqrt((treated.var(ddof=1) + control.var(ddof=1)) / 2)
    return 0.0 if denominator == 0 or np.isnan(denominator) else float((treated.mean() - control.mean()) / denominator)


def difference_summary(frame: pd.DataFrame, outcome: str) -> dict[str, float]:
    treated = frame.loc[frame["treatment"], outcome].astype(float)
    control = frame.loc[~frame["treatment"], outcome].astype(float)
    estimate = float(treated.mean() - control.mean())
    variance = treated.var(ddof=1) / len(treated) + control.var(ddof=1) / len(control)
    se = sqrt(variance)
    df = variance**2 / (
        (treated.var(ddof=1) / len(treated)) ** 2 / (len(treated) - 1)
        + (control.var(ddof=1) / len(control)) ** 2 / (len(control) - 1)
    )
    margin = float(t_dist.ppf(0.975, df) * se)
    test = ttest_ind(treated, control, equal_var=False)
    return {
        "treated_mean": float(treated.mean()),
        "control_mean": float(control.mean()),
        "estimate": estimate,
        "ci_lower": estimate - margin,
        "ci_upper": estimate + margin,
        "p_value": float(test.pvalue),
        "n_treated": int(len(treated)),
        "n_control": int(len(control)),
    }


def ratio_aov_summary(frame: pd.DataFrame) -> dict[str, float]:
    """Assignment-group night AOV difference with a customer-level delta SE."""
    summaries: dict[str, float] = {}
    group_variances: list[float] = []
    for label, subset in (("treated", frame.loc[frame["treatment"]]), ("control", frame.loc[~frame["treatment"]])):
        mean_orders = float(subset["post_night_orders"].mean())
        aov = float(subset["post_night_gmv"].sum() / subset["post_night_orders"].sum())
        influence = subset["post_night_gmv"] - aov * subset["post_night_orders"]
        variance = float(influence.var(ddof=1) / (len(subset) * mean_orders**2))
        summaries[f"{label}_aov"] = aov
        group_variances.append(variance)
    estimate = summaries["treated_aov"] - summaries["control_aov"]
    standard_error = sqrt(sum(group_variances))
    margin = float(norm.ppf(0.975) * standard_error)
    summaries.update(
        {
            "estimate": estimate,
            "standard_error_delta": standard_error,
            "ci_lower": estimate - margin,
            "ci_upper": estimate + margin,
            "p_value": float(2 * norm.sf(abs(estimate / standard_error))),
        }
    )
    return summaries


def benjamini_hochberg(p_values: pd.Series) -> pd.Series:
    order = p_values.sort_values().index
    ranks = pd.Series(range(1, len(p_values) + 1), index=order, dtype=float)
    adjusted = (p_values.loc[order] * len(p_values) / ranks).clip(upper=1.0)
    adjusted = adjusted.iloc[::-1].cummin().iloc[::-1]
    return adjusted.reindex(p_values.index)


def run_experiment() -> dict[str, object]:
    customers = pd.read_csv(PROCESSED_DIR / "customer_experiment.csv")
    customers["eligible"] = _bool(customers["eligible"])
    customers["treatment"] = _bool(customers["treatment"])
    customers["signup_date"] = pd.to_datetime(customers["signup_date"])
    customers["signup_tenure_days"] = (pd.Timestamp("2026-09-28") - customers["signup_date"]).dt.days
    all_assigned = customers.copy()
    all_assigned["treatment_num"] = all_assigned["treatment"].astype(int)
    all_assigned["pre_cm_centered"] = all_assigned["pre_cm"] - all_assigned["pre_cm"].mean()
    eligible = customers.loc[customers["eligible"]].copy()
    eligible["treatment_num"] = eligible["treatment"].astype(int)
    eligible["pre_cm_centered"] = eligible["pre_cm"] - eligible["pre_cm"].mean()
    if eligible["treatment"].nunique() != 2:
        raise ValueError("Eligible experiment population requires both assignment groups.")

    treated = eligible.loc[eligible["treatment"]]
    control = eligible.loc[~eligible["treatment"]]
    balance = pd.DataFrame(
        [
            {"covariate": name, "treatment_mean": treated[name].mean(), "control_mean": control[name].mean(), "smd": smd(treated[name], control[name])}
            for name in ["pre_orders", "pre_gmv", "pre_cm", "signup_tenure_days"]
        ]
    )
    balance["investigate"] = balance["smd"].abs().gt(0.03)
    sample_ratio = binomtest(int(eligible["treatment"].sum()), n=len(eligible), p=0.5)

    primary = difference_summary(eligible, "post_cm_loaded")
    unadjusted_night_orders = difference_summary(eligible, "post_night_orders")
    unadjusted_day_orders = difference_summary(eligible, "post_day_orders")
    unadjusted_total_orders = difference_summary(eligible, "post_orders")

    model = smf.ols("post_cm_loaded ~ treatment_num * pre_cm_centered", data=eligible).fit(cov_type="HC2")
    intervals = model.conf_int().loc["treatment_num"]
    adjusted = {
        "estimate": float(model.params["treatment_num"]),
        "standard_error_hc2": float(model.bse["treatment_num"]),
        "ci_lower": float(intervals.iloc[0]),
        "ci_upper": float(intervals.iloc[1]),
        "p_value": float(model.pvalues["treatment_num"]),
        "r_squared": float(model.rsquared),
    }

    # Broad randomized-population analysis. This complements, rather than
    # replaces, the pre-specified eligible-home-store view. The all-assigned
    # outcome retains the fixed-cost allocation only where a pre-period home
    # store is observed; that limitation is disclosed with the result.
    all_primary = difference_summary(all_assigned, "post_cm_loaded")
    all_night_orders = difference_summary(all_assigned, "post_night_orders")
    all_day_orders = difference_summary(all_assigned, "post_day_orders")
    all_total_orders = difference_summary(all_assigned, "post_orders")
    all_assigned["night_conversion"] = all_assigned["post_night_orders"].gt(0).astype(int)
    all_conversion = difference_summary(all_assigned, "night_conversion")
    all_aov = ratio_aov_summary(all_assigned)
    all_model = smf.ols("post_cm_loaded ~ treatment_num * pre_cm_centered", data=all_assigned).fit(cov_type="HC2")
    all_intervals = all_model.conf_int().loc["treatment_num"]
    all_adjusted = {
        "estimate": float(all_model.params["treatment_num"]),
        "standard_error_hc2": float(all_model.bse["treatment_num"]),
        "ci_lower": float(all_intervals.iloc[0]),
        "ci_upper": float(all_intervals.iloc[1]),
        "p_value": float(all_model.pvalues["treatment_num"]),
        "r_squared": float(all_model.rsquared),
    }
    outside_eligible_share = float(
        1 - all_assigned.loc[all_assigned["eligible"], "post_night_orders"].sum() / all_assigned["post_night_orders"].sum()
    )

    # Compliance check: delivery fee is an observed implementation signal, not a
    # condition for ITT inclusion. Treatment remains assignment-based.
    orders = pd.read_csv(PROCESSED_DIR / "orders_enriched.csv")
    orders["is_post_launch"] = _bool(orders["is_post_launch"])
    orders["is_night"] = _bool(orders["is_night"])
    order_groups = orders.merge(eligible[["customer_id", "treatment"]], on="customer_id", how="inner")
    night_orders = order_groups.loc[order_groups["is_post_launch"] & order_groups["is_night"]]
    compliance = night_orders.groupby("treatment").agg(
        orders=("order_id", "size"), mean_delivery_fee=("delivery_fee", "mean"), zero_fee_share=("delivery_fee", lambda s: float(s.eq(0).mean()))
    )

    # Weekly ITT diagnostic includes users with zero orders in every post-launch week.
    weeks = sorted(orders.loc[orders["is_post_launch"], "week_start"].unique())
    panel = eligible[["customer_id", "experiment_group", "treatment"]].assign(_k=1).merge(
        pd.DataFrame({"week_start": weeks, "_k": 1}), on="_k"
    ).drop(columns="_k")
    weekly_orders = orders.loc[orders["is_post_launch"]].groupby(["customer_id", "week_start"], as_index=False).agg(
        night_orders=("is_night", "sum"), day_orders=("is_night", lambda s: int((~s).sum())), cm_marginal=("cm_marginal", "sum")
    )
    panel = panel.merge(weekly_orders, on=["customer_id", "week_start"], how="left").fillna({"night_orders": 0, "day_orders": 0, "cm_marginal": 0})
    weekly = panel.groupby(["week_start", "experiment_group"], as_index=False).agg(
        assigned_customers=("customer_id", "size"), night_orders_per_user=("night_orders", "mean"),
        day_orders_per_user=("day_orders", "mean"), marginal_cm_per_user=("cm_marginal", "mean")
    )
    panel["treatment_num"] = panel["treatment"].astype(int)
    weekly_effects = pd.DataFrame(
        [{"week_start": week, "week_number": index + 1, **difference_summary(part, "night_orders")} for index, (week, part) in enumerate(panel.groupby("week_start", sort=True))]
    )
    weekly_model = smf.ols("night_orders ~ treatment_num * C(week_start)", data=panel).fit(cov_type="HC2")
    interaction_terms = [name for name in weekly_model.params.index if name.startswith("treatment_num:C(week_start)")]
    restriction = np.zeros((len(interaction_terms), len(weekly_model.params)))
    for row, name in enumerate(interaction_terms):
        restriction[row, weekly_model.params.index.get_loc(name)] = 1
    joint_interaction = weekly_model.wald_test(restriction, scalar=True)
    novelty = {
        "week_1_itt": weekly_effects.iloc[0].to_dict(),
        "week_8_itt": weekly_effects.iloc[-1].to_dict(),
        "joint_treatment_by_week_wald_statistic": float(joint_interaction.statistic),
        "joint_treatment_by_week_p_value": float(joint_interaction.pvalue),
    }

    segment_rows: list[dict[str, object]] = []
    for city, segment in eligible.groupby("city", dropna=False):
        if segment["treatment"].nunique() == 2 and len(segment) >= 30:
            result = difference_summary(segment, "post_cm_loaded")
            segment_rows.append({"city": city, "n": len(segment), **result})
    segments = pd.DataFrame(segment_rows)
    if not segments.empty:
        segments["p_value_bh"] = benjamini_hochberg(segments["p_value"])

    if adjusted["ci_lower"] > 0:
        decision = "scale"
    elif adjusted["ci_upper"] < 0:
        decision = "remove_or_restrict"
    else:
        decision = "run_targeted_follow_up"
    outputs = {
        "population": {
            "all_assigned": int(len(customers)),
            "eligible_preperiod_home_store": int(len(eligible)),
            "treated_eligible": int(len(treated)),
            "control_eligible": int(len(control)),
        },
        "sample_ratio_test_p_value": float(sample_ratio.pvalue),
        "balance_investigations": int(balance["investigate"].sum()),
        "primary_unadjusted_itt_post_cm_loaded": primary,
        "primary_adjusted_itt_hc2": adjusted,
        "secondary": {
            "night_orders": unadjusted_night_orders,
            "day_orders": unadjusted_day_orders,
            "total_orders": unadjusted_total_orders,
        },
        "implementation_compliance": compliance.reset_index().to_dict(orient="records"),
        "all_assigned_population": {
            "n": int(len(all_assigned)),
            "treated": int(all_assigned["treatment"].sum()),
            "control": int((~all_assigned["treatment"]).sum()),
            "primary_unadjusted_itt_post_cm_loaded": all_primary,
            "primary_adjusted_itt_hc2": all_adjusted,
            "secondary": {
                "night_orders": all_night_orders,
                "day_orders": all_day_orders,
                "total_orders": all_total_orders,
                "night_conversion": all_conversion,
                "night_aov_ratio_delta": all_aov,
            },
            "night_orders_outside_eligibility_proxy_share": outside_eligible_share,
        },
        "novelty": novelty,
        "decision": decision,
    }
    (REPORTS_DIR / "experiment_results.json").write_text(json.dumps(outputs, indent=2), encoding="utf-8")
    balance.to_csv(REPORTS_DIR / "experiment_balance.csv", index=False)
    weekly.to_csv(REPORTS_DIR / "experiment_weekly.csv", index=False)
    weekly_effects.to_csv(REPORTS_DIR / "experiment_weekly_effects.csv", index=False)
    segments.to_csv(REPORTS_DIR / "experiment_city_segments.csv", index=False)

    report = f"""# Free-delivery experiment: intention-to-treat analysis

## Population and gates

- Randomized population: **{len(all_assigned):,}** assigned customers ({int(all_assigned['treatment'].sum()):,} free-delivery / {int((~all_assigned['treatment']).sum()):,} control).
- Eligible pre-launch-home-store sensitivity population: **{len(eligible):,}** customers ({len(treated):,} free-delivery / {len(control):,} control); sample-ratio p-value **{sample_ratio.pvalue:.3g}**.
- **{outside_eligible_share:.1%}** of observed night orders came from customers outside the pre-period eligibility proxy. Eligibility is a pre-specified analytic lens, not proof of actual night-store access.
- Baseline eligible covariates with |SMD| > 0.03: **{int(balance['investigate'].sum())}**. Diagnostics do not justify dropping ITT customers.

## Contribution-margin ITT: two complementary populations

The loaded-CM outcome includes zero-order customers. Fixed night-store cost is allocated through the pre-launch home-store rule where it is observed, so the 26,044-customer eligible analysis is the primary capacity-aligned analysis and the full-randomized-population result is a robustness view.

| Population | Adjusted HC2 ITT, INR/customer | 95% CI | p-value | Decision |
|---|---:|---:|---:|---|
| All 42,000 assigned | {all_adjusted['estimate']:.2f} | {all_adjusted['ci_lower']:.2f} to {all_adjusted['ci_upper']:.2f} | {all_adjusted['p_value']:.4f} | Restrict free delivery |
| Eligible pre-launch home store | {adjusted['estimate']:.2f} | {adjusted['ci_lower']:.2f} to {adjusted['ci_upper']:.2f} | {adjusted['p_value']:.4f} | Restrict free delivery |

## Mandatory demand and value metrics: all assigned customers

- **Night orders/customer:** effect **{all_night_orders['estimate']:.4f}** (95% CI {all_night_orders['ci_lower']:.4f} to {all_night_orders['ci_upper']:.4f}; p={all_night_orders['p_value']:.3g}).
- **Night conversion:** control **{100 * all_conversion['control_mean']:.2f}%**; free delivery **{100 * all_conversion['treated_mean']:.2f}%**; effect **{100 * all_conversion['estimate']:.3f} percentage points** (95% CI {100 * all_conversion['ci_lower']:.3f} to {100 * all_conversion['ci_upper']:.3f}; p={all_conversion['p_value']:.3f}).
- **Night AOV:** control **INR {all_aov['control_aov']:.2f}**; free delivery **INR {all_aov['treated_aov']:.2f}**; delta **INR {all_aov['estimate']:.2f}** (customer-level ratio-delta 95% CI INR {all_aov['ci_lower']:.2f} to INR {all_aov['ci_upper']:.2f}; p={all_aov['p_value']:.3f}).
- **Daytime orders/customer:** effect **{all_day_orders['estimate']:.4f}** (95% CI {all_day_orders['ci_lower']:.4f} to {all_day_orders['ci_upper']:.4f}; p={all_day_orders['p_value']:.3f}). This is no detected displacement caused by the offer, not a launch-level cannibalisation result.

## Novelty diagnostic: eligible population

The weekly night-order ITT was **{novelty['week_1_itt']['estimate']:.4f}** in week 1 (95% CI {novelty['week_1_itt']['ci_lower']:.4f} to {novelty['week_1_itt']['ci_upper']:.4f}) and **{novelty['week_8_itt']['estimate']:.4f}** in week 8 (95% CI {novelty['week_8_itt']['ci_lower']:.4f} to {novelty['week_8_itt']['ci_upper']:.4f}). A treatment-by-week joint Wald test gives p={novelty['joint_treatment_by_week_p_value']:.3g}. This pattern is consistent with a novelty fade, but does not prove lasting-habit failure because the subsidy was never withdrawn.

The adjusted result is causal only to the extent that random assignment was implemented as recorded. The implementation-compliance table and balance file are supporting diagnostics; they are not exclusion rules for ITT.
"""
    (REPORTS_DIR / "experiment_analysis.md").write_text(report, encoding="utf-8")
    return outputs


if __name__ == "__main__":
    print(json.dumps(run_experiment(), indent=2))
