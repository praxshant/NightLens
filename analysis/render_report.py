"""Generate the public competition report from reproducible NightLens outputs."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Circle, Drawing, Line, String
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from src.config import PROCESSED_DIR, REPORTS_DIR


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output" / "pdf" / "NightLens_Competition_Report.pdf"


def money(value: float, decimals: int = 0) -> str:
    return f"INR {value:,.{decimals}f}"


def pct(value: float, decimals: int = 2) -> str:
    return f"{value:.{decimals}f}%"


def as_bool(frame: pd.DataFrame, column: str) -> pd.Series:
    return frame[column].astype("string").str.casefold().eq("true")


def make_styles() -> dict[str, ParagraphStyle]:
    sample = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("title", parent=sample["Title"], fontName="Helvetica-Bold", fontSize=28, leading=34, textColor=colors.HexColor("#14532D"), alignment=TA_CENTER, spaceAfter=12),
        "subtitle": ParagraphStyle("subtitle", parent=sample["Normal"], fontName="Helvetica", fontSize=12, leading=17, alignment=TA_CENTER, textColor=colors.HexColor("#36543C"), spaceAfter=18),
        "h1": ParagraphStyle("h1", parent=sample["Heading1"], fontName="Helvetica-Bold", fontSize=18, leading=22, textColor=colors.HexColor("#14532D"), spaceBefore=8, spaceAfter=8),
        "h2": ParagraphStyle("h2", parent=sample["Heading2"], fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=colors.HexColor("#1F5130"), spaceBefore=8, spaceAfter=5),
        "body": ParagraphStyle("body", parent=sample["BodyText"], fontName="Helvetica", fontSize=9.4, leading=13, textColor=colors.HexColor("#1B2B20"), spaceAfter=6),
        "small": ParagraphStyle("small", parent=sample["BodyText"], fontName="Helvetica", fontSize=7.4, leading=9.2, textColor=colors.HexColor("#334155"), spaceAfter=3),
        "table": ParagraphStyle("table", parent=sample["BodyText"], fontName="Helvetica", fontSize=7.4, leading=9.0, textColor=colors.HexColor("#152016")),
        "table_head": ParagraphStyle("table_head", parent=sample["BodyText"], fontName="Helvetica-Bold", fontSize=7.4, leading=9.0, textColor=colors.white),
        "callout": ParagraphStyle("callout", parent=sample["BodyText"], fontName="Helvetica-Bold", fontSize=11, leading=15, textColor=colors.HexColor("#7F1D1D"), borderColor=colors.HexColor("#FECACA"), borderWidth=0.75, borderPadding=10, backColor=colors.HexColor("#FFF7ED"), spaceAfter=10),
    }


def P(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(text, style)


def page_chrome(canvas, doc) -> None:  # type: ignore[no-untyped-def]
    canvas.saveState()
    width, height = A4
    canvas.setStrokeColor(colors.HexColor("#C9D8CA"))
    canvas.line(1.6 * cm, height - 1.25 * cm, width - 1.6 * cm, height - 1.25 * cm)
    canvas.setFont("Helvetica-Bold", 7.5)
    canvas.setFillColor(colors.HexColor("#14532D"))
    canvas.drawString(1.6 * cm, height - 0.95 * cm, "NIGHTLENS | COMPETITION REPORT")
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#475569"))
    canvas.drawRightString(width - 1.6 * cm, 0.85 * cm, f"Page {doc.page}")
    canvas.drawString(1.6 * cm, 0.85 * cm, "India AI Open | Reproducible analytical submission")
    canvas.restoreState()


def result_table(rows: list[list[str]], widths: list[float], st: dict[str, ParagraphStyle]) -> Table:
    rendered = [[P(cell, st["table_head"] if index == 0 else st["table"]) for cell in row] for index, row in enumerate(rows)]
    table = Table(rendered, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14532D")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#C9D8CA")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F8F3")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def vertical_bar_chart(labels: list[str], values: list[float], title: str, unit_label: str) -> Drawing:
    """A compact decision chart with a zero baseline for positive/negative CM."""
    drawing = Drawing(17.2 * cm, 8.2 * cm)
    drawing.add(String(0, 7.75 * cm, title, fontName="Helvetica-Bold", fontSize=10, fillColor=colors.HexColor("#14532D")))
    chart = VerticalBarChart()
    chart.x, chart.y, chart.width, chart.height = 1.4 * cm, 1.1 * cm, 14.9 * cm, 5.7 * cm
    chart.data = [values]
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.fontName = "Helvetica"
    chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.labels.fontName = "Helvetica"
    chart.valueAxis.labels.fontSize = 7
    lower = min(0.0, min(values) * 1.15)
    upper = max(0.0, max(values) * 1.15)
    span = upper - lower
    chart.valueAxis.valueMin = lower
    chart.valueAxis.valueMax = upper
    chart.valueAxis.valueStep = max(1.0, round(span / 4, -3))
    chart.bars[0].fillColor = colors.HexColor("#B91C1C")
    chart.bars[0].strokeColor = colors.HexColor("#7F1D1D")
    drawing.add(chart)
    drawing.add(String(1.4 * cm, 0.35 * cm, unit_label, fontName="Helvetica", fontSize=7, fillColor=colors.HexColor("#475569")))
    return drawing


def interval_line_chart(labels: list[str], estimates: list[float], lowers: list[float], uppers: list[float], title: str, unit_label: str) -> Drawing:
    """Render estimate points with 95% confidence intervals without image files."""
    drawing = Drawing(17.2 * cm, 8.2 * cm)
    drawing.add(String(0, 7.75 * cm, title, fontName="Helvetica-Bold", fontSize=10, fillColor=colors.HexColor("#14532D")))
    left, bottom, width, height = 1.4 * cm, 1.2 * cm, 14.9 * cm, 5.6 * cm
    min_y = min(0.0, min(lowers))
    max_y = max(0.0, max(uppers))
    pad = max((max_y - min_y) * 0.12, 0.005)
    min_y -= pad
    max_y += pad

    def y_pos(value: float) -> float:
        return bottom + (value - min_y) / (max_y - min_y) * height

    x_values = [left + index * width / max(len(labels) - 1, 1) for index in range(len(labels))]
    zero_y = y_pos(0)
    drawing.add(Line(left, zero_y, left + width, zero_y, strokeColor=colors.HexColor("#94A3B8"), strokeDashArray=[2, 2]))
    for index, (label, estimate, lower, upper) in enumerate(zip(labels, estimates, lowers, uppers)):
        x = x_values[index]
        drawing.add(Line(x, y_pos(lower), x, y_pos(upper), strokeColor=colors.HexColor("#0E7490"), strokeWidth=1.0))
        drawing.add(Line(x - 0.08 * cm, y_pos(lower), x + 0.08 * cm, y_pos(lower), strokeColor=colors.HexColor("#0E7490")))
        drawing.add(Line(x - 0.08 * cm, y_pos(upper), x + 0.08 * cm, y_pos(upper), strokeColor=colors.HexColor("#0E7490")))
        drawing.add(Circle(x, y_pos(estimate), 2.4, fillColor=colors.HexColor("#14532D"), strokeColor=colors.HexColor("#14532D")))
        drawing.add(String(x - 0.15 * cm, 0.75 * cm, label, fontName="Helvetica", fontSize=7, fillColor=colors.HexColor("#334155")))
    for value in [min_y, 0.0, max_y]:
        drawing.add(String(0.05 * cm, y_pos(value) - 2, f"{value:.3f}", fontName="Helvetica", fontSize=6.5, fillColor=colors.HexColor("#475569")))
    drawing.add(String(1.4 * cm, 0.28 * cm, unit_label, fontName="Helvetica", fontSize=7, fillColor=colors.HexColor("#475569")))
    return drawing


def build_report() -> Path:
    """Write a self-contained report after `make all` has generated marts."""
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    st = make_styles()
    orders = pd.read_csv(PROCESSED_DIR / "orders_enriched.csv")
    refunds = pd.read_csv(PROCESSED_DIR / "refunds_enriched.csv")
    calendar = pd.read_csv(PROCESSED_DIR / "store_night_calendar.csv")
    store_hour = pd.read_csv(PROCESSED_DIR / "store_hour_pnl.csv")
    weekly_effects = pd.read_csv(REPORTS_DIR / "experiment_weekly_effects.csv")
    event_contrast = pd.read_csv(REPORTS_DIR / "launch_event_contrast.csv")
    audit = json.loads((PROCESSED_DIR / "data_audit.json").read_text(encoding="utf-8"))
    experiment = json.loads((REPORTS_DIR / "experiment_results.json").read_text(encoding="utf-8"))
    bonus_daytime = json.loads((REPORTS_DIR / "bonus_daytime.json").read_text(encoding="utf-8"))
    bonus_forecast = json.loads((REPORTS_DIR / "bonus_forecast.json").read_text(encoding="utf-8"))
    assignment_city_balance = pd.read_csv(REPORTS_DIR / "experiment_assignment_city_balance.csv")
    economics = json.loads((REPORTS_DIR / "economics_results.json").read_text(encoding="utf-8"))
    launch = json.loads((REPORTS_DIR / "launch_did_results.json").read_text(encoding="utf-8"))

    orders["is_post_launch"] = as_bool(orders, "is_post_launch")
    orders["is_night"] = as_bool(orders, "is_night")
    orders["on_time"] = as_bool(orders, "on_time")
    refunds["is_post_launch"] = as_bool(refunds, "is_post_launch")
    post = orders.loc[orders["is_post_launch"]].copy()
    post_refunds = refunds.loc[refunds["is_post_launch"]].copy()
    post["day_part"] = post["is_night"].map({True: "Night", False: "Day"})
    post_refunds["day_part"] = post_refunds["is_night"].map({True: "Night", False: "Day"})
    city_gmv = post.groupby("city")["gmv"].sum()
    city_refunds = post_refunds.groupby("city")["refund_amount"].sum()
    city_net = (city_gmv - city_refunds.reindex(city_gmv.index, fill_value=0)).sort_values(ascending=False)
    aov = post.groupby("day_part")["gmv"].mean()
    on_time = 100 * post.groupby("day_part")["on_time"].mean()
    gross_part = post.groupby("day_part")["gmv"].sum()
    refund_rate = 100 * post_refunds.groupby("day_part")["refund_amount"].sum().reindex(gross_part.index, fill_value=0) / gross_part
    night = post.loc[post["is_night"]]
    night_orders_by_customer = night.groupby("customer_id").size()
    repeat_rate = 100 * night_orders_by_customer.ge(2).mean()
    night_variable_cm = float(night["cm_before_refund"].sum())
    day_cm = float(post.loc[~post["is_night"], "cm_before_refund"].sum())
    night_fixed = float(calendar["fixed_night_store_cost"].sum())
    night_cm_per_order = (night_variable_cm - night_fixed) / len(night)
    day_cm_per_order = day_cm / len(post.loc[~post["is_night"]])
    city_night = night.groupby("city").agg(orders=("order_id", "size"), variable_cm=("cm_before_refund", "sum"))
    city_fixed = calendar.groupby("city")["fixed_night_store_cost"].sum()
    city_night["cm_per_order"] = (city_night["variable_cm"] - city_fixed.reindex(city_night.index, fill_value=0)) / city_night["orders"]
    worst_city = city_night["cm_per_order"].idxmin()
    assignment = pd.read_csv(PROCESSED_DIR / "experiment_assignment_clean.csv")
    night_by_customer = night.groupby("customer_id").size().rename("night_orders")
    q12 = assignment.join(night_by_customer, on="customer_id").fillna({"night_orders": 0}).groupby("experiment_group").agg(users=("customer_id", "size"), night_orders=("night_orders", "sum"))
    q12["orders_per_user"] = q12["night_orders"] / q12["users"]
    q12_lift = 100 * (q12.loc["free_delivery", "orders_per_user"] / q12.loc["control", "orders_per_user"] - 1)
    adjusted = experiment["primary_adjusted_itt_hc2"]
    secondary = experiment["secondary"]
    all_assigned = experiment["all_assigned_population"]
    all_adjusted = all_assigned["primary_adjusted_itt_hc2"]
    all_secondary = all_assigned["secondary"]
    novelty = experiment["novelty"]
    randomization = experiment["randomization_diagnostics"]
    eligible_city_balance = assignment_city_balance.loc[
        assignment_city_balance["population"].eq("eligible")
    ]
    eligible_city_summary = "; ".join(
        f"{row.city}: {int(row.treated):,} treated/{int(row.control):,} control (p={row.srm_p_value:.3f})"
        for row in eligible_city_balance.itertuples()
    )
    city_hour_pnl = store_hour.groupby(["city", "hour_ist"], as_index=False)["contribution_margin"].sum()
    city_pnl = city_hour_pnl.groupby("city", as_index=False)["contribution_margin"].sum().sort_values("contribution_margin")
    positive_store_hour_cells = int(store_hour.groupby(["store_id", "hour_ist"])["contribution_margin"].sum().gt(0).sum())
    loss_making_stores = int(store_hour.groupby("store_id")["contribution_margin"].sum().lt(0).sum())

    doc = SimpleDocTemplate(str(OUTPUT), pagesize=A4, rightMargin=1.6 * cm, leftMargin=1.6 * cm, topMargin=1.65 * cm, bottomMargin=1.35 * cm, title="NightLens Competition Report", author="Prashant Gagneja")
    story: list[object] = []
    story.extend([
        Spacer(1, 2.5 * cm),
        P("NightLens", st["title"]),
        P("Experimental Analytics and Commercial Decision Intelligence for Quick Commerce", st["subtitle"]),
        P("India AI Open | Night Owl delivery launch and free-delivery experiment", st["subtitle"]),
        Spacer(1, 0.8 * cm),
        P("Decision: Do not scale the observed night operation or blanket free-delivery offer. Run a constrained contribution-repair pilot first.", st["callout"]),
        P("This report is generated from the versioned cleaning, mart-building, economics, experiment, and launch-analysis modules. It separates observed commercial outcomes, randomized-offer evidence, exploratory launch evidence, and hypothetical scenario outputs.", st["body"]),
        Spacer(1, 0.35 * cm),
        result_table([
            ["Decision metric", "Result", "Interpretation"],
            ["Observed night contribution", money(economics["night_contribution_margin"]), "Negative after variable costs, refund-margin reversal, and all enabled store-night costs."],
            ["Observed density", f"{economics['orders_per_store_hour']:.2f} orders/store-hour", f"Below the {economics['break_even_orders_per_store_hour']:.2f} break-even density."],
            ["Eligible offer ITT", f"{money(adjusted['estimate'], 2)} per assigned customer", f"95% CI {money(adjusted['ci_lower'], 2)} to {money(adjusted['ci_upper'], 2)}."],
            ["Offer night-demand effect", f"+{all_secondary['night_orders']['estimate']:.3f} orders/customer", f"95% CI +{all_secondary['night_orders']['ci_lower']:.3f} to +{all_secondary['night_orders']['ci_upper']:.3f}."],
        ], [4.0 * cm, 5.0 * cm, 8.0 * cm], st),
        Spacer(1, 0.6 * cm),
        P("Prepared for a business decision. Monetary values are INR. Night means 00:00-03:59 IST; post-launch begins 28 September 2026 at 00:00 IST.", st["small"]),
        PageBreak(),
        P("1. Analytical approach and data quality", st["h1"]),
        P("The raw data is not modified. The cleaning pipeline removes test events, collapses source-mirror duplicates by order ID and event status, standardizes city aliases, interprets Z timestamps as UTC before conversion to IST, and treats naive timestamps as IST. Delivered and refunded events remain distinct, then refunds are linked to their delivered parent order.", st["body"]),
        result_table([
            ["Audit check", "Result", "Why it matters"],
            ["Raw order events", f"{audit['raw_order_rows']:,}", "Complete input event volume."],
            ["Duplicate events removed", f"{audit['duplicate_event_rows_removed']:,}", "Prevents mirrored source records from inflating metrics."],
            ["UTC-stamped values normalized", f"{audit['utc_stamped_raw_rows']:,}", "Places night orders in their correct IST hour."],
            ["City aliases standardized", f"{audit['city_alias_rows_standardized']:,}", "Normalizes city spelling variants before city-level results."],
            ["Test events removed", f"{audit['test_event_rows_removed']:,}", "Excluded before analytical delivery metrics."],
            ["Cancelled events excluded", f"{audit['cancelled_event_rows_excluded_from_delivery_metrics']:,}", "Retained for audit but excluded from delivery and revenue metrics."],
            ["Clean delivered orders", f"{audit['clean_delivered_orders']:,}", "One delivery record per cleaned order ID."],
            ["Unmatched refunds", f"{audit['unmatched_refund_events']:,}", "Must remain zero for refund reconciliation."],
        ], [4.2 * cm, 3.4 * cm, 9.4 * cm], st),
        P("Economics formula", st["h2"]),
        P("Pre-refund contribution = 22% x (GMV - discount) + delivery fee - rider cost by IST order hour - INR 7 packaging. Every enabled store-night receives the supplied INR 2,300 cost, including zero-order nights. For decision views, a 22% refund-margin reversal is also charged against refunded GMV.", st["body"]),
        P("Store-hour reporting uses orders per store-hour, never rider-hour: rider working hours and utilization are unavailable. Fixed nightly cost is allocated evenly across four reporting hours solely to create an hourly P&L; it does not assert partial-hour cost savings.", st["body"]),
        P("2. Answers to the 12 business questions", st["h1"]),
    ])
    city_text = "; ".join(f"{city}: {money(value)}" for city, value in city_net.items())
    question_queries = [
        "q01_delivered_orders.sql", "q02_net_gmv_by_city.sql", "q03_night_order_share.sql",
        "q04_aov_by_day_part.sql", "q05_on_time_by_day_part.sql", "q06_cm_per_order.sql",
        "q07_worst_city_night_cm.sql", "q08_night_repeat_rate.sql", "q09_refund_rate_by_day_part.sql",
        "q10_duplicate_events_removed.sql", "q11_utc_timestamped_rows.sql", "q12_experiment_night_orders.sql",
    ]
    questions = [
        ["1", "Delivered orders after cleaning", f"{len(orders):,}", question_queries[0]],
        ["2", "Net GMV by city since launch", city_text, question_queries[1]],
        ["3", "Night-order share since launch", pct(100 * post["is_night"].mean()), question_queries[2]],
        ["4", "AOV: night vs day", f"Night {money(aov['Night'], 2)}; Day {money(aov['Day'], 2)}", question_queries[3]],
        ["5", "On-time rate: night vs day", f"Night {pct(on_time['Night'])}; Day {pct(on_time['Day'])}", question_queries[4]],
        ["6", "CM per order: night vs day", f"Night {money(night_cm_per_order, 2)}; Day {money(day_cm_per_order, 2)}", question_queries[5]],
        ["7", "Most-negative night CM per order", f"{worst_city}: {money(city_night.loc[worst_city, 'cm_per_order'], 2)}", question_queries[6]],
        ["8", "Night repeat rate", pct(repeat_rate), question_queries[7]],
        ["9", "Refund rate: night vs day", f"Night {pct(refund_rate['Night'])}; Day {pct(refund_rate['Day'])}", question_queries[8]],
        ["10", "Duplicate order events removed", f"{audit['duplicate_event_rows_removed']:,}", question_queries[9]],
        ["11", "Raw timestamps stamped UTC", f"{audit['utc_stamped_raw_rows']:,}", question_queries[10]],
        ["12", "Night orders per assigned user", f"Free {q12.loc['free_delivery', 'orders_per_user']:.4f}; Control {q12.loc['control', 'orders_per_user']:.4f}; Lift {pct(q12_lift)}", question_queries[11]],
    ]
    story.append(result_table([["#", "Business question", "Verified answer", "Query / calculation"]] + questions, [0.75 * cm, 4.3 * cm, 6.8 * cm, 5.8 * cm], st))
    story.extend([
        Spacer(1, 0.25 * cm),
        P("The final column names the exact executable query in sql/questions/. Run python -m sql.run_answers to execute all twelve against the regenerated marts; the answer table is rebuilt by src.build_marts.", st["small"]),
        PageBreak(),
        P("3. Randomized free-delivery experiment", st["h1"]),
        P("The evaluation is assignment-based intention-to-treat. The 26,044-customer pre-launch-home-store population is the capacity-aligned primary analysis: eligibility is fixed before treatment and zero-order customers remain in every denominator. The all-42,000 result is a sensitivity because fixed night-store cost is allocated only to customers with a pre-launch eligible home store; it is not fully loaded for everyone.", st["body"]),
        result_table([
            ["Population", "Adjusted CM ITT (HC2)", "95% CI", "p-value", "Interpretation"],
            ["26,044 eligible", money(adjusted['estimate'], 2), f"{money(adjusted['ci_lower'], 2)} to {money(adjusted['ci_upper'], 2)}", f"{adjusted['p_value']:.4f}", "Capacity-aligned primary"],
            ["42,000 assigned", money(all_adjusted['estimate'], 2), f"{money(all_adjusted['ci_lower'], 2)} to {money(all_adjusted['ci_upper'], 2)}", f"{all_adjusted['p_value']:.4f}", "Partial cost-allocation sensitivity"],
        ], [3.0 * cm, 3.2 * cm, 4.3 * cm, 1.8 * cm, 5.3 * cm], st),
        result_table([
            ["Assignment diagnostic", "Assigned free-delivery", "Control", "50/50 exact p"],
            ["All 42,000 assigned", f"{randomization['all_assigned']['treated']:,}", f"{randomization['all_assigned']['control']:,}", f"{randomization['all_assigned']['srm_p_value']:.3f}"],
            ["26,044 eligible", f"{randomization['eligible']['treated']:,}", f"{randomization['eligible']['control']:,}", f"{randomization['eligible']['srm_p_value']:.3f}"],
        ], [5.0 * cm, 4.3 * cm, 4.0 * cm, 4.3 * cm], st),
        P(f"The eligible ratio is a modest flag, not proof of failed randomization. City-specific eligible treatment/control counts and exact p-values: {eligible_city_summary}. Assignment is not associated with city (4x2 chi-square p={randomization['eligible']['city_assignment_chi_square_p_value']:.3f}). Verify assignment and eligibility records.", st["small"]),
        P(f"The recommendation is robust across both populations. {100 * all_assigned['night_orders_outside_eligibility_proxy_share']:.1f}% of observed night orders were placed outside the pre-period eligibility proxy, so eligibility must not be interpreted as proof of actual access.", st["body"]),
        result_table([
            ["All-assigned demand/value metric", "Control", "Free delivery", "Effect and significance"],
            ["Night orders/customer", f"{all_secondary['night_orders']['control_mean']:.4f}", f"{all_secondary['night_orders']['treated_mean']:.4f}", f"+{all_secondary['night_orders']['estimate']:.4f}; 95% CI +{all_secondary['night_orders']['ci_lower']:.4f} to +{all_secondary['night_orders']['ci_upper']:.4f}; p={all_secondary['night_orders']['p_value']:.2g}"],
            ["Night conversion", f"{100 * all_secondary['night_conversion']['control_mean']:.2f}%", f"{100 * all_secondary['night_conversion']['treated_mean']:.2f}%", f"+{100 * all_secondary['night_conversion']['estimate']:.3f} pp; 95% CI {100 * all_secondary['night_conversion']['ci_lower']:.3f} to {100 * all_secondary['night_conversion']['ci_upper']:.3f}; p={all_secondary['night_conversion']['p_value']:.3f}"],
            ["Night AOV", money(all_secondary['night_aov_ratio_delta']['control_aov'], 2), money(all_secondary['night_aov_ratio_delta']['treated_aov'], 2), f"{money(all_secondary['night_aov_ratio_delta']['estimate'], 2)}; 95% CI {money(all_secondary['night_aov_ratio_delta']['ci_lower'], 2)} to {money(all_secondary['night_aov_ratio_delta']['ci_upper'], 2)}; p={all_secondary['night_aov_ratio_delta']['p_value']:.3f}"],
            ["Day orders/customer", f"{all_secondary['day_orders']['control_mean']:.4f}", f"{all_secondary['day_orders']['treated_mean']:.4f}", f"{all_secondary['day_orders']['estimate']:.4f}; p={all_secondary['day_orders']['p_value']:.3f}"],
        ], [4.0 * cm, 3.1 * cm, 3.1 * cm, 7.4 * cm], st),
        P("Interpretation: free delivery increased night order frequency but not conversion or AOV, and it decreased fully loaded contribution. Daytime-order frequency does not show detected displacement caused by the offer; that result must not be reinterpreted as evidence about cannibalisation caused by launching night delivery.", st["body"]),
        PageBreak(),
        P("4. Novelty pattern and exploratory launch DiD", st["h1"]),
        interval_line_chart(
            [f"W{int(value)}" for value in weekly_effects["week_number"]],
            weekly_effects["estimate"].tolist(), weekly_effects["ci_lower"].tolist(), weekly_effects["ci_upper"].tolist(),
            "Weekly eligible-customer night-order ITT with 95% confidence intervals", "Effect in night orders per eligible assigned customer"
        ),
        P(f"The weekly eligible ITT fell from {novelty['week_1_itt']['estimate']:.4f} in week 1 (95% CI {novelty['week_1_itt']['ci_lower']:.4f} to {novelty['week_1_itt']['ci_upper']:.4f}) to {novelty['week_8_itt']['estimate']:.4f} in week 8 (95% CI {novelty['week_8_itt']['ci_lower']:.4f} to {novelty['week_8_itt']['ci_upper']:.4f}). Customer-clustered treatment-by-week joint Wald p={novelty['joint_treatment_by_week_p_value']:.3g} ({novelty['customer_clusters']:,} customer clusters). This is a novelty-fade signal, not proof of habit failure, because the subsidy was never withdrawn.", st["body"]),
        P("Exploratory launch DiD", st["h2"]),
        P("An exploratory store-level DiD estimates the night-enabled-store x post-launch difference in fully loaded all-day CM with store and calendar-week fixed effects. The estimate is not a stand-alone causal proof because stores were not randomized, there are 28 store clusters, demand can shift between nearby stores, and the short window overlaps seasonal events.", st["body"]),
        result_table([
            ["DiD output", "Result"],
            ["Difference in fully loaded CM", f"{money(launch['did_cm_loaded_per_store_week'], 2)} per store-week"],
            ["Store-clustered 95% CI", f"{money(launch['cluster_ci_lower'], 2)} to {money(launch['cluster_ci_upper'], 2)}"],
            ["Clustered p-value", f"{launch['cluster_p_value']:.2g}"],
            ["Wild-cluster p-value (499 draws)", f"{launch['wild_cluster_bootstrap_p_value']:.3f}"],
        ], [6.5 * cm, 11.1 * cm], st),
        interval_line_chart(
            ["Launch" if int(value) == 0 else str(int(value)) for value in event_contrast["relative_week"]],
            event_contrast["effect_vs_last_pre_week"].tolist(), event_contrast["effect_vs_last_pre_week"].tolist(), event_contrast["effect_vs_last_pre_week"].tolist(),
            "Event-time treated-control contrast relative to final pre-launch week", "Descriptive fully loaded CM contrast per store-week; no confidence intervals shown"
        ),
        P("The event-time contrast is descriptive, not an inferential event-study. The DiD remains exploratory: stores were not randomized, there are only 28 store clusters, nearby demand may redistribute, and the short window overlaps seasonal events.", st["body"]),
        P("5. Store-hour economics and break-even", st["h1"]),
        result_table([
            ["Metric", "Observed result"],
            ["Night orders", f"{economics['night_orders']:,}"],
            ["Fully loaded night contribution", money(economics["night_contribution_margin"])],
            ["Observed order density", f"{economics['orders_per_store_hour']:.2f} orders per enabled store-hour"],
            ["Break-even density", f"{economics['break_even_orders_per_store_hour']:.2f} orders per enabled store-hour"],
            ["Remaining density gap", f"{economics['additional_orders_per_store_hour']:.2f} additional orders per store-hour"],
            ["Equivalent fee uplift", f"{money(economics['break_even_fee_uplift_per_order'], 2)} per observed night order"],
            ["Directional AOV uplift", f"{money(economics['break_even_aov_uplift'], 2)} per observed night order, at 22% margin"],
            ["Best city-hour", f"{economics['best_city_hour']['city']} at {economics['best_city_hour']['hour_ist']:02d}:00, {money(economics['best_city_hour']['cm'])}"],
            ["Worst city-hour", f"{economics['worst_city_hour']['city']} at {economics['worst_city_hour']['hour_ist']:02d}:00, {money(economics['worst_city_hour']['cm'])}"],
        ], [6.5 * cm, 11.1 * cm], st),
        vertical_bar_chart(city_pnl["city"].tolist(), city_pnl["contribution_margin"].tolist(), "Observed fully loaded night contribution by city", "INR contribution margin over the observed launch window"),
        P(f"Only {positive_store_hour_cells} of 64 store-hour cells are positive after allocated costs, and all {loss_making_stores} enabled stores are loss-making across their full four-hour operating window. Bengaluru is closest to break-even; Gurugram and Hyderabad concentrate most of the loss. Closing an unprofitable hour does not automatically improve profit because the nightly fixed store cost can remain while positive variable contribution is removed.", st["body"]),
        P("The fee and AOV figures are break-even arithmetic under observed mix, not demand forecasts. The dashboard simulator makes fee response and cost reduction explicit user inputs; it must not be used as evidence that a scenario will occur.", st["body"]),
        PageBreak(),
        P("6. Bonus analyses | behavior beyond the experiment", st["h1"]),
        P("These analyses are highlighted separately because they answer different questions from the randomized free-delivery ITT.", st["body"]),
        result_table([
            ["Bonus question", "Result", "What it means"],
            ["Do night adopters order more in the day?", f"{bonus_daytime['adjusted_day_order_change_difference']:+.3f} day orders/customer (95% CI {bonus_daytime['ci_lower']:+.3f} to {bonus_daytime['ci_upper']:+.3f}; p={bonus_daytime['p_value']:.3f})", f"Adjusted association among {bonus_daytime['n_customers']:,} customers; no clear daytime lift detected."],
            ["What was the four-week demand benchmark?", f"{bonus_forecast['forecast_total']:,.0f} orders; empirical 90% block range {bonus_forecast['range_lower_90']:,.0f}-{bonus_forecast['range_upper_90']:,.0f}", f"{bonus_forecast['forecast_start']} to {bonus_forecast['forecast_end']}; {bonus_forecast['selected_model']} selected by rolling-origin WAPE {bonus_forecast['rolling_origin_wape']:.1%}."],
        ], [4.1 * cm, 6.3 * cm, 7.2 * cm], st),
        P(f"Daytime spillover is observational: the 8-week night-adopter cohort ({bonus_daytime['night_adopters']:,} adopters) is selected after launch, and adjustment cannot remove unmeasured selection. The forecast is retrospective from the {bonus_forecast['data_cutoff']} cutoff, based on only {bonus_forecast['rolling_origins']} rolling validation blocks ({bonus_forecast['validation_days_with_overlap']} overlapping day errors); its empirical range is not a formal prediction interval or a current operating forecast.", st["body"]),
        P("Notebook: analysis/night_owl_analysis.ipynb. Exported calculations: reports/bonus_daytime.json and reports/bonus_forecast.json.", st["small"]),
        PageBreak(),
        P("7. CFO memo", st["h1"]),
        P("<b>Decision:</b> Do not expand the night footprint or keep blanket free delivery unchanged. Run a small, measured pilot in the strongest city-hour cells. Make contribution, not order growth, the pass/fail test.", st["body"]),
        P("<b>What the numbers say:</b> Across 56 nights, 16 enabled stores handled 29,343 orders and generated INR 714,893 in fully loaded losses, about INR 24 lost per night order. Stores averaged 8.19 orders per open store-hour; the supplied cost model needs 12.54 to break even.", st["body"]),
        P(f"In the capacity-aligned cohort, free delivery added {secondary['night_orders']['estimate']:.3f} night orders per customer but reduced adjusted contribution by {money(abs(adjusted['estimate']), 2)} (95% CI: {money(adjusted['ci_lower'], 2)} to {money(adjusted['ci_upper'], 2)}). Conversion and basket value did not show a reliable lift. There are encouraging signs: 85.7% of night customers ordered at night again, and 80.3% of night deliveries were on time. Those justify a better test, not ignoring the loss.", st["body"]),
        P("We also checked whether night customers became stronger daytime customers. After adjusting for their pre-launch activity, their daytime-order change was 0.034 orders per customer lower than for customers who never ordered at night (95% CI: -0.089 to +0.022; p=0.234). There is no clear daytime spillover. This is an association because night adoption was not randomized.", st["body"]),
        P("<b>Next step:</b> For four weeks, test a limited set of better-performing store-hours against a paid-delivery or no-waiver comparison. Finance tracks fully loaded contribution per assigned customer and store-night; Operations tracks on-time delivery and refunds. Review weekly and keep the pilot small.", st["body"]),
        P(f"<b>Scale only if</b> a controlled test shows positive fully loaded contribution with a confidence interval above zero while service and refund guardrails hold. The full assignment ratio check is not flagged (p={randomization['all_assigned']['srm_p_value']:.3f}); the eligible subset is modestly flagged (p={randomization['eligible']['srm_p_value']:.3f}). No city-specific eligible ratio test is below .05 (city association p={randomization['eligible']['city_assignment_chi_square_p_value']:.3f}), but verify assignment and eligibility records. The all-assigned CM estimate ({money(all_adjusted['estimate'], 2)}) is only a partial fixed-cost-allocation sensitivity. The launch comparison is observational, rider hours are missing, and hourly cost allocation does not prove that closing an hour saves that share of nightly cost.", st["body"]),
        PageBreak(),
        P("8. Reproducibility, disclosure, and limitations", st["h1"]),
        P("Run make all (or the documented Windows module sequence) to rebuild cleaning, marts, economics, ITT, DiD, and tests; then run python -m sql.run_answers. The Streamlit application can generate derived marts from a clean deployment. Each answer query is individually versioned in sql/questions/.", st["body"]),
        P("AI tooling supported early code, documentation, and methodological checks. The project corrected an early zero-capable bootstrap p-value with a finite-sample adjustment, added the all-assigned population after the first eligible-only emphasis, and added conversion and AOV tests. The versioned pipeline produces the numerical results and must be reviewed by the project owner before submission. Key limitations: no rider working hours; launch DiD is exploratory; refund accounting differs between the specified Q6 formula and the decision metric; no customer targeting policy is claimed without held-out validation.", st["body"]),
    ])
    doc.build(story, onFirstPage=page_chrome, onLaterPages=page_chrome)
    return OUTPUT


if __name__ == "__main__":
    print(build_report())
