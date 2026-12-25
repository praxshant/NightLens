"""NightLens - experimental analytics and commercial decision intelligence."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analysis.economics import run_economics
from analysis.experiment import run_experiment
from analysis.launch_did import run_launch_did
from src.build_marts import build_marts
from src.clean import clean_sources
from src.config import PROCESSED_DIR, REPORTS_DIR


st.set_page_config(
    page_title="NightLens | Decision Intelligence",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource(show_spinner="Preparing reproducible decision marts…")
def ensure_artifacts() -> None:
    """Build artifacts on a clean deployment; reuse them during local exploration."""
    required = [
        PROCESSED_DIR / "orders_enriched.csv",
        REPORTS_DIR / "experiment_results.json",
        REPORTS_DIR / "economics_results.json",
        REPORTS_DIR / "launch_did_results.json",
    ]
    if not all(path.exists() for path in required):
        clean_sources()
        build_marts()
        run_economics()
        run_experiment()
        run_launch_did()


@st.cache_data(show_spinner=False)
def load_data() -> dict[str, object]:
    ensure_artifacts()
    orders = pd.read_csv(PROCESSED_DIR / "orders_enriched.csv")
    assignments = pd.read_csv(PROCESSED_DIR / "experiment_assignment_clean.csv")
    orders = orders.merge(
        assignments[["customer_id", "experiment_group"]],
        on="customer_id",
        how="left",
        validate="many_to_one",
    )
    orders["experiment_group"] = orders["experiment_group"].fillna("unassigned")
    return {
        "orders": orders,
        "store_hour": pd.read_csv(PROCESSED_DIR / "store_hour_pnl.csv"),
        "customers": pd.read_csv(PROCESSED_DIR / "customer_experiment.csv"),
        "event": pd.read_csv(REPORTS_DIR / "launch_event_contrast.csv"),
        "weekly_effects": pd.read_csv(REPORTS_DIR / "experiment_weekly_effects.csv"),
        "break_even_city": pd.read_csv(REPORTS_DIR / "break_even_city.csv"),
        "break_even_store_hour": pd.read_csv(REPORTS_DIR / "break_even_store_hour.csv"),
        "answers": (REPORTS_DIR / "12_business_questions.md").read_text(encoding="utf-8"),
        "assignment_city_balance": pd.read_csv(REPORTS_DIR / "experiment_assignment_city_balance.csv"),
        "audit": json.loads((PROCESSED_DIR / "data_audit.json").read_text(encoding="utf-8")),
        "experiment": json.loads((REPORTS_DIR / "experiment_results.json").read_text(encoding="utf-8")),
        "bonus_daytime": json.loads((REPORTS_DIR / "bonus_daytime.json").read_text(encoding="utf-8")),
        "bonus_forecast": json.loads((REPORTS_DIR / "bonus_forecast.json").read_text(encoding="utf-8")),
        "economics": json.loads((REPORTS_DIR / "economics_results.json").read_text(encoding="utf-8")),
        "launch": json.loads((REPORTS_DIR / "launch_did_results.json").read_text(encoding="utf-8")),
    }


def boolean(frame: pd.DataFrame, name: str) -> pd.Series:
    return frame[name].astype("string").str.casefold().eq("true")


def hour_band(hour: int) -> str:
    if hour < 4:
        return "Night (00-03)"
    if hour < 10:
        return "Morning (04-09)"
    if hour < 16:
        return "Afternoon (10-15)"
    return "Evening (16-23)"


def money(value: float, decimals: int = 0) -> str:
    return f"INR {value:,.{decimals}f}"


def metric_grid(items: list[tuple[str, str, str | None]]) -> None:
    columns = st.columns(len(items))
    for column, (label, value, help_text) in zip(columns, items):
        column.metric(label, value, help=help_text)


def bar_chart(frame: pd.DataFrame, category: str, value: str, title: str, alt: str, *, color: str | None = None) -> None:
    series: dict[str, object] = {"type": "bar", "encode": {"x": category, "y": value}}
    if color:
        series["itemStyle"] = {"color": color}
    st.echarts_chart(
        {
            "title": {"text": title, "left": "center"},
            "tooltip": {"trigger": "axis", "valueFormatter": "%,.0f"},
            "dataset": {"source": frame},
            "grid": {"left": 55, "right": 20, "top": 55, "bottom": 45},
            "xAxis": {"type": "category", "axisLabel": {"interval": 0}},
            "yAxis": {"type": "value"},
            "series": [series],
        },
        height=350,
        alt=alt,
    )


def line_chart(frame: pd.DataFrame, x: str, series_columns: list[str], title: str, alt: str) -> None:
    st.echarts_chart(
        {
            "title": {"text": title, "left": "center"},
            "tooltip": {"trigger": "axis", "valueFormatter": "%,.0f"},
            "legend": {"top": 28},
            "dataset": {"source": frame},
            "grid": {"left": 55, "right": 20, "top": 70, "bottom": 45},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value"},
            "series": [{"type": "line", "name": name, "encode": {"x": x, "y": name}, "smooth": True} for name in series_columns],
        },
        height=360,
        alt=alt,
    )


data = load_data()
orders = data["orders"]
orders["is_post_launch"] = boolean(orders, "is_post_launch")
orders["is_night"] = boolean(orders, "is_night")
orders["on_time"] = boolean(orders, "on_time")
orders["hour_band"] = orders["hour_ist"].map(hour_band)

with st.sidebar:
    st.title("NightLens")
    st.caption("Experimental Analytics & Commercial Decision Intelligence")
    st.divider()
    cities = sorted(orders["city"].dropna().unique())
    selected_cities = st.multiselect("Cities", cities, default=cities, help="Filters descriptive and operational views. Causal estimates retain their pre-specified eligible population.")
    hour_bands = ["Night (00-03)", "Morning (04-09)", "Afternoon (10-15)", "Evening (16-23)"]
    selected_hour_bands = st.multiselect("Hour bands (IST)", hour_bands, default=hour_bands)
    weeks = sorted(orders["week_start"].dropna().unique())
    selected_weeks = st.multiselect("Weeks", weeks, default=weeks)
    experiment_groups = sorted(orders["experiment_group"].dropna().unique())
    selected_experiment_groups = st.multiselect("Experiment group", experiment_groups, default=experiment_groups)
    include_post = st.checkbox("Post-launch orders only", value=True)
    st.divider()
    st.caption("Night is 00:00-03:59 IST. Descriptive views use all selected filters; causal ITT remains on its pre-specified population. Currency: INR.")
    if st.button("Rebuild local artifacts", width="stretch", help="Rerun the reproducible cleaning and analysis pipeline."):
        clean_sources()
        build_marts()
        run_economics()
        run_experiment()
        run_launch_did()
        load_data.clear()
        st.rerun()

view_orders = orders.loc[orders["city"].isin(selected_cities)].copy()
view_orders = view_orders.loc[view_orders["hour_band"].isin(selected_hour_bands)]
view_orders = view_orders.loc[view_orders["week_start"].isin(selected_weeks)]
view_orders = view_orders.loc[view_orders["experiment_group"].isin(selected_experiment_groups)]
if include_post:
    view_orders = view_orders.loc[view_orders["is_post_launch"]]
active_order_counts = view_orders.groupby("customer_id").size()
selected_repeat_rate = 100 * active_order_counts.ge(2).mean() if len(active_order_counts) else 0.0
selected_on_time_rate = 100 * view_orders["on_time"].mean() if len(view_orders) else 0.0
selected_aov = float(view_orders["gmv"].mean()) if len(view_orders) else 0.0
selected_cm_per_order = float(view_orders["cm_loaded_order"].sum() / len(view_orders)) if len(view_orders) else 0.0

st.title("NightLens")
st.caption("Decision intelligence for the Night Owl delivery launch and free-delivery experiment")

overview, profitability, experiment_tab, customers_tab, simulator, audit_tab = st.tabs(
    ["Executive overview", "Profitability intelligence", "Experiment intelligence", "Customer intelligence", "Strategy simulator", "Data audit"]
)

with overview:
    launch = data["launch"]
    economics = data["economics"]
    experiment = data["experiment"]
    adjusted = experiment["primary_adjusted_itt_hc2"]
    st.warning("Recommendation: do not scale the observed night operation or its blanket free-delivery offer. First close the store-hour contribution gap through a constrained, measured pilot.")
    metric_grid(
        [
            ("Delivered orders", f"{len(view_orders):,}", "Clean delivered orders in the selected filters."),
            ("Gross GMV", money(float(view_orders["gmv"].sum())), "Selected delivered-order GMV before refunds."),
            ("AOV", money(selected_aov, 2), "Average delivered GMV per selected order."),
            ("Margin / order", money(selected_cm_per_order, 2), "Refund-adjusted contribution after allocated night-store cost."),
            ("Repeat rate", f"{selected_repeat_rate:.2f}%", "Customers with 2+ selected orders among customers with at least one."),
            ("On-time", f"{selected_on_time_rate:.2f}%", "Selected deliveries within the promised minutes."),
        ]
    )
    metric_grid(
        [
            ("Night contribution margin", money(economics["night_contribution_margin"]), "Fully loaded margin across all observed post-launch night operations."),
            ("Orders per store-hour", f"{economics['orders_per_store_hour']:.2f}", "Observed order density across enabled store-hours."),
            ("Break-even density", f"{economics['break_even_orders_per_store_hour']:.2f}", "Density needed if variable margin is unchanged."),
            ("Eligible free-delivery ITT", money(adjusted["estimate"], 2), "Capacity-aligned, city/pre-period-adjusted CM per eligible assigned customer."),
        ]
    )
    left, right = st.columns(2)
    with left:
        city_margin = view_orders.loc[view_orders["is_night"]].groupby("city", as_index=False)["cm_loaded_order"].sum().sort_values("cm_loaded_order")
        bar_chart(city_margin, "city", "cm_loaded_order", "Night contribution margin by city", "Bar chart of fully loaded night contribution margin by city.", color="#B91C1C")
    with right:
        post = view_orders.loc[view_orders["is_post_launch"]].copy()
        post["day_part"] = post["is_night"].map({True: "Night", False: "Day"})
        service = post.groupby("day_part", as_index=False).agg(on_time_rate=("on_time", "mean"))
        service["on_time_rate"] *= 100
        bar_chart(service, "day_part", "on_time_rate", "On-time rate by day part (%)", "Bar chart comparing night and day on-time service rates.", color="#0E7490")
    st.subheader("Decision logic")
    st.markdown(
        "Observed night operations are loss-making after the fixed store-night cost. The randomized offer increased night orders, but its adjusted fully loaded contribution effect is negative with a confidence interval below zero. The launch DiD is exploratory and directionally negative; it supports caution rather than serving as stand-alone causal proof."
    )
    st.subheader("Bonus analysis: beyond the offer experiment")
    bonus_left, bonus_right = st.columns(2)
    with bonus_left:
        daytime = data["bonus_daytime"]
        st.metric(
            "Adjusted daytime change among night adopters",
            f"{daytime['adjusted_day_order_change_difference']:+.3f} orders/customer",
            help="Night adopters versus non-adopters, adjusted for pre-period behavior, city, and assignment.",
        )
        st.caption(
            f"95% CI {daytime['ci_lower']:+.3f} to {daytime['ci_upper']:+.3f}; "
            f"p={daytime['p_value']:.3f}. Observational only: night adoption was self-selected."
        )
    with bonus_right:
        forecast = data["bonus_forecast"]
        st.metric("Historical four-week night forecast", f"{forecast['forecast_total']:,.0f} orders")
        st.caption(
            f"{forecast['forecast_start']} to {forecast['forecast_end']}; "
            f"empirical 90% block range {forecast['range_lower_90']:,.0f}-{forecast['range_upper_90']:,.0f}; "
            f"rolling-origin WAPE {forecast['rolling_origin_wape']:.1%}."
        )
        st.warning(
            f"Retrospective benchmark from the {forecast['data_cutoff']} data cutoff—not a current forecast. "
            "The range uses only three validation blocks."
        )
    weekly_view = view_orders.groupby("week_start", as_index=False).agg(
        orders=("order_id", "size"),
        gmv=("gmv", "sum"),
        contribution=("cm_loaded_order", "sum"),
    )
    weekly_view["aov"] = weekly_view["gmv"] / weekly_view["orders"]
    weekly_view["cm_per_order"] = weekly_view["contribution"] / weekly_view["orders"]
    st.subheader("Weekly trend within selected filters")
    st.dataframe(weekly_view, width="stretch", hide_index=True)
    with st.expander("Drill down to the latest matching orders"):
        detail_columns = [
            "order_id", "created_ist", "city", "store_id", "customer_id",
            "experiment_group", "hour_band", "gmv", "discount", "delivery_fee",
            "cm_loaded_order", "on_time",
        ]
        latest_orders = view_orders.sort_values("created_ist", ascending=False).loc[:, detail_columns].head(500)
        st.caption(f"Showing the latest {len(latest_orders):,} matching rows, up to 500.")
        st.dataframe(latest_orders, width="stretch", hide_index=True)

with profitability:
    st.subheader("Store x hour unit economics")
    st.caption("Orders per store-hour is the reporting unit. Rider working hours are not present in the data. Fixed nightly cost is allocated equally across 00:00-03:59 only for reporting; closing one hour does not automatically remove one quarter of the store-night cost.")
    hourly = data["store_hour"].copy()
    hourly = hourly.loc[hourly["city"].isin(selected_cities)]
    overall_store_hour = data["store_hour"].copy()
    positive_cells = int(overall_store_hour.groupby(["store_id", "hour_ist"])["contribution_margin"].sum().gt(0).sum())
    loss_making_stores = int(overall_store_hour.groupby("store_id")["contribution_margin"].sum().lt(0).sum())
    city_loss = overall_store_hour.groupby("city")["contribution_margin"].sum()
    gurugram_hyderabad_share = float((-city_loss.reindex(["Gurugram", "Hyderabad"]).sum()) / (-city_loss.sum()))
    metric_grid(
        [
            ("Positive store-hour cells", f"{positive_cells} / 64", "Refund-adjusted contribution after allocated reporting costs."),
            ("Loss-making enabled stores", f"{loss_making_stores} / 16", "Across the full observed four-hour night window."),
            ("Gurugram + Hyderabad loss share", f"{gurugram_hyderabad_share:.0%}", "Share of aggregate observed night contribution loss."),
            ("Closest city to break-even", "Bengaluru", "Directional observed comparison, not a scale recommendation."),
        ]
    )
    hourly_summary = hourly.groupby(["city", "hour_ist"], as_index=False).agg(orders=("orders", "sum"), contribution_margin=("contribution_margin", "sum"))
    hourly_summary["label"] = hourly_summary["city"] + " | " + hourly_summary["hour_ist"].astype(str).str.zfill(2) + ":00"
    bar_chart(hourly_summary.sort_values("contribution_margin"), "label", "contribution_margin", "Contribution margin by city and hour", "Bar chart of store-hour contribution margin by city and hour.")
    st.dataframe(
        data["break_even_store_hour"].loc[lambda x: x["city"].isin(selected_cities)].sort_values("contribution_margin"),
        width="stretch",
        hide_index=True,
        column_config={
            "contribution_margin": st.column_config.NumberColumn("Contribution margin", format="INR %,.0f"),
            "break_even_fee_uplift_per_order": st.column_config.NumberColumn("Fee uplift / order", format="INR %,.2f"),
            "break_even_aov_uplift": st.column_config.NumberColumn("AOV uplift", format="INR %,.2f"),
        },
    )
    st.info("Closing a loss-making hour is not automatically profitable: the nightly store cost may remain while positive variable contribution disappears. Evaluate any closure as a full-night operational scenario, not by removing an allocated hourly cost mechanically.")

with experiment_tab:
    st.subheader("Randomized free-delivery experiment")
    primary = experiment["primary_unadjusted_itt_post_cm_loaded"]
    secondary = experiment["secondary"]
    all_population = experiment["all_assigned_population"]
    all_secondary = all_population["secondary"]
    randomization = experiment["randomization_diagnostics"]
    st.info(
        f"Assignment checks: all 42,000 users {randomization['all_assigned']['treated']:,} treatment / "
        f"{randomization['all_assigned']['control']:,} control (50/50 p={randomization['all_assigned']['srm_p_value']:.3f}); "
        f"eligible users {randomization['eligible']['treated']:,} / {randomization['eligible']['control']:,} "
        f"(p={randomization['eligible']['srm_p_value']:.3f}). Eligible assignment-by-city chi-square "
        f"p={randomization['eligible']['city_assignment_chi_square_p_value']:.3f}; verify assignment and "
        "eligibility records. This modest eligible-only flag is not, by itself, proof that randomization failed."
    )
    city_balance = data["assignment_city_balance"].loc[
        data["assignment_city_balance"]["population"].eq("eligible")
    ]
    st.dataframe(city_balance, width="stretch", hide_index=True)
    metric_grid(
        [
            ("All randomized customers", f"{all_population['n']:,}", "Broader randomized-population robustness analysis."),
            ("Eligible adjusted ITT", money(adjusted["estimate"], 2), "Primary capacity-aligned CM per eligible customer; city/pre-CM-adjusted HC2."),
            ("All-assigned sensitivity", money(all_population['primary_adjusted_itt_hc2']['estimate'], 2), "Partial fixed-cost allocation; not fully loaded for all randomized customers."),
            ("All-assigned night order lift", f"{all_secondary['night_orders']['estimate']:.3f}", "Incremental night orders per randomized customer."),
        ]
    )
    population_comparison = pd.DataFrame(
        [
            {"Population": "26,044 eligible; capacity-aligned primary", "Adjusted CM ITT": adjusted["estimate"], "CI lower": adjusted["ci_lower"], "CI upper": adjusted["ci_upper"], "p-value": adjusted["p_value"], "Cost allocation": "Pre-launch eligible home-store cost"},
            {"Population": "42,000 assigned; sensitivity", "Adjusted CM ITT": all_population["primary_adjusted_itt_hc2"]["estimate"], "CI lower": all_population["primary_adjusted_itt_hc2"]["ci_lower"], "CI upper": all_population["primary_adjusted_itt_hc2"]["ci_upper"], "p-value": all_population["primary_adjusted_itt_hc2"]["p_value"], "Cost allocation": "Eligible subset only; partial"},
        ]
    )
    st.dataframe(population_comparison, width="stretch", hide_index=True, column_config={"Adjusted CM ITT": st.column_config.NumberColumn(format="INR %,.2f"), "CI lower": st.column_config.NumberColumn(format="INR %,.2f"), "CI upper": st.column_config.NumberColumn(format="INR %,.2f"), "p-value": st.column_config.NumberColumn(format="%.4f")})
    comparison = pd.DataFrame(
        [
            {"Outcome": "Night orders / customer", "Control": all_secondary["night_orders"]["control_mean"], "Free delivery": all_secondary["night_orders"]["treated_mean"]},
            {"Outcome": "Day orders / customer", "Control": all_secondary["day_orders"]["control_mean"], "Free delivery": all_secondary["day_orders"]["treated_mean"]},
            {"Outcome": "Total orders / customer", "Control": all_secondary["total_orders"]["control_mean"], "Free delivery": all_secondary["total_orders"]["treated_mean"]},
            {"Outcome": "Loaded CM / customer", "Control": all_population["primary_unadjusted_itt_post_cm_loaded"]["control_mean"], "Free delivery": all_population["primary_unadjusted_itt_post_cm_loaded"]["treated_mean"]},
        ]
    )
    st.echarts_chart(
        {
            "title": {"text": "ITT comparison: eligible assigned customers", "left": "center"},
            "tooltip": {"trigger": "axis", "valueFormatter": "%,.2f"},
            "legend": {"top": 28},
            "dataset": {"source": comparison},
            "grid": {"left": 60, "right": 20, "top": 70, "bottom": 50},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value"},
            "series": [{"type": "bar", "name": "Control"}, {"type": "bar", "name": "Free delivery"}],
        },
        height=380,
        alt="Grouped bars comparing experimental group means for orders and loaded contribution margin.",
    )
    conversion = all_secondary["night_conversion"]
    aov = all_secondary["night_aov_ratio_delta"]
    st.info(f"All-assigned conversion: control {100 * conversion['control_mean']:.2f}% vs free delivery {100 * conversion['treated_mean']:.2f}% (effect {100 * conversion['estimate']:.3f} pp, 95% CI {100 * conversion['ci_lower']:.3f} to {100 * conversion['ci_upper']:.3f}, p={conversion['p_value']:.3f}). Night AOV: {money(aov['control_aov'], 2)} vs {money(aov['treated_aov'], 2)} (delta {money(aov['estimate'], 2)}, 95% CI {money(aov['ci_lower'], 2)} to {money(aov['ci_upper'], 2)}, p={aov['p_value']:.3f}).")
    weekly_effects = data["weekly_effects"].copy()
    weekly_effects["week"] = "W" + weekly_effects["week_number"].astype(str)
    line_chart(weekly_effects, "week", ["estimate", "ci_lower", "ci_upper"], "Eligible weekly night-order ITT with 95% intervals", "Line chart of weekly eligible-customer night-order treatment effect and its confidence interval.")
    novelty = experiment["novelty"]
    st.caption(
        f"Novelty diagnostic: ITT moves from {novelty['week_1_itt']['estimate']:.3f} in week 1 to "
        f"{novelty['week_8_itt']['estimate']:.3f} in week 8; joint treatment-by-week Wald "
        f"p={novelty['joint_treatment_by_week_p_value']:.3g} with customer-clustered standard errors "
        f"({novelty['customer_clusters']:,} customer clusters). This supports a fade pattern, not a claim "
        "about lasting habit because the offer was never withdrawn."
    )

with customers_tab:
    st.subheader("Customer behavior and the displacement check")
    st.caption("The free-delivery experiment is assessed intention-to-treat: every eligible assigned customer remains in their group, including zero-order customers.")
    customers = data["customers"].copy()
    customers["eligible"] = boolean(customers, "eligible")
    customers["treatment"] = boolean(customers, "treatment")
    eligible = customers.loc[customers["eligible"]]
    customer_summary = eligible.groupby("experiment_group", as_index=False).agg(
        assigned_customers=("customer_id", "size"), night_orders_per_customer=("post_night_orders", "mean"), day_orders_per_customer=("post_day_orders", "mean"), total_orders_per_customer=("post_orders", "mean"), loaded_cm_per_customer=("post_cm_loaded", "mean")
    )
    st.dataframe(customer_summary, width="stretch", hide_index=True)
    repeat_base = view_orders.loc[view_orders["is_post_launch"] & view_orders["is_night"]].groupby("customer_id").size()
    repeat_rate = 100 * repeat_base.ge(2).mean() if len(repeat_base) else 0
    st.metric("Observed night repeat rate", f"{repeat_rate:.2f}%", help="Customers with at least two observed post-launch night orders among customers with at least one.")
    st.warning("This dashboard does not claim fraud from transactional patterns. Any abuse screen should flag anomalies for review, not label confirmed fraud without independent evidence.")

with simulator:
    st.subheader("Policy simulator")
    st.caption("Hypothetical scenarios are deliberately separated from observed results. Inputs are assumptions, not estimates recovered from the experiment.")
    default_fee = float(data["economics"]["break_even_fee_uplift_per_order"])
    default_orders = float(data["economics"]["additional_orders_per_store_hour"])
    col1, col2, col3 = st.columns(3)
    with col1:
        fee_change = st.number_input("Night delivery-fee change per order", min_value=-50.0, max_value=100.0, value=default_fee, step=1.0, format="%.2f")
    with col2:
        demand_response = st.slider("Demand response to fee change (%)", min_value=-100, max_value=100, value=-10, help="Assumption: total orders change by this percentage. Negative values model demand loss after a fee increase.") / 100
    with col3:
        nightly_cost_reduction = st.slider("Nightly store-cost reduction (%)", min_value=0, max_value=100, value=0) / 100
    observed_orders = float(data["economics"]["night_orders"])
    observed_cm = float(data["economics"]["night_contribution_margin"])
    modeled_orders = observed_orders * (1 + demand_response)
    avoided_fixed_cost = 16 * 56 * 2300 * nightly_cost_reduction
    modeled_cm = observed_cm + fee_change * modeled_orders + avoided_fixed_cost
    metric_grid(
        [
            ("Observed night CM", money(observed_cm), "Observed fully loaded result."),
            ("Scenario orders", f"{modeled_orders:,.0f}", "Observed orders adjusted only by the demand-response assumption."),
            ("Scenario night CM", money(modeled_cm), "Hypothetical output under all visible assumptions."),
            ("Observed density gap", f"{default_orders:.2f} orders/store-hour", "Gap before modeled levers."),
        ]
    )
    if modeled_cm >= 0:
        st.success("This selected hypothetical clears the aggregate break-even line. Validate it in a controlled pilot before treating it as a forecast.")
    else:
        st.error("This selected hypothetical remains below aggregate break-even. It is not a recommendation to scale.")

with audit_tab:
    st.subheader("Reproducibility and data audit")
    audit = data["audit"]
    metric_grid(
        [
            ("Raw order events", f"{audit['raw_order_rows']:,}", None),
            ("Duplicates removed", f"{audit['duplicate_event_rows_removed']:,}", "Source-mirror duplicates by order ID plus event status."),
            ("UTC timestamps normalized", f"{audit['utc_stamped_raw_rows']:,}", "Z timestamps interpreted as UTC then converted to IST."),
            ("Delivered clean orders", f"{audit['clean_delivered_orders']:,}", None),
        ]
    )
    audit_detail = pd.DataFrame([
        {"Audit step": "Events after duplicate removal", "Count": audit["events_after_duplicate_removal"], "Treatment": "One business event per order ID and status."},
        {"Audit step": "Test events removed", "Count": audit["test_event_rows_removed"], "Treatment": "Excluded before delivery and refund metrics."},
        {"Audit step": "City-alias rows standardized", "Count": audit["city_alias_rows_standardized"], "Treatment": "Bangalore/BLR to Bengaluru; Bombay to Mumbai; Gurgaon to Gurugram; Hyd to Hyderabad."},
        {"Audit step": "Cancelled events excluded", "Count": audit["cancelled_event_rows_excluded_from_delivery_metrics"], "Treatment": "Retained in clean events for audit, excluded from delivered/revenue metrics."},
        {"Audit step": "Linked refund events", "Count": audit["clean_refund_events"], "Treatment": "Reconciled to parent delivered order IDs."},
    ])
    st.dataframe(audit_detail, width="stretch", hide_index=True)
    st.markdown("#### Verified answers to the 12 business questions")
    st.markdown(data["answers"])
    st.markdown("#### Guardrails")
    st.markdown("- Cleaning and mart-building are deterministic Python modules; `make all` reruns the analysis and metric tests.\n- Refund records reconcile to delivered parent orders; enabled-store nightly cost covers zero-order nights.\n- The technical report documents the causal scope, assumptions, uncertainty, and known limitations.")
