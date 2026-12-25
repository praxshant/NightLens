# Zippto Night Owl dataset analysis

## Scope and data-quality checks

- Raw order rows: **340,249**
- Duplicate raw order/status rows removed: **3,702**
- Raw timestamps explicitly stamped UTC: **102,224**
- Clean delivered orders (all 16 weeks): **316,981**
- Analysis window: launch at 2026-09-28 00:00 IST through 2026-11-22; 56 calendar nights.
- Refund rows not matched to a delivered order after cleaning: **0**.

Cleaning used business-event deduplication (`order_id` + `status`), removed test rows, normalized city aliases, treated Z-suffixed timestamps as UTC and unzoned values as IST, and kept only delivered rows as orders. This collapses mirrored app/legacy records while retaining each refund as a distinct event. Refunds were matched to their delivered order to inherit city and night/day classification.

## Answers

| # | Business question | Answer | Reproducible calculation |
|---:|---|---|---|
| 1 | Delivered orders after cleaning | **316,981** | `clean: dedupe order_id + status; exclude tests; status = DELIVERED` |
| 2 | Net GMV by city since launch | Ranked below | `sum(delivered gmv) - sum(abs(refund gmv))`, grouped by original-order city |
| 3 | Night-order share since launch | **16.89%** | `night delivered orders / all delivered orders` |
| 4 | AOV: night vs day | Night **INR 475.08**; day **INR 575.30** | `mean(gmv)` by IST hour (00:00-03:59 vs all other hours) |
| 5 | On-time %: night vs day | Night **80.31%**; day **66.58%** | `delivered_minutes <= promised_minutes`, averaged by day part |
| 6 | Contribution margin per order: night vs day | Night **INR -21.52**; day **INR 97.17** | Cost-sheet formula; night cost includes every enabled store-night |
| 7 | Most-negative city CM per night order | **Hyderabad: INR -52.14** | City night CM divided by city night orders; every enabled store-night included |
| 8 | Night repeat rate | **85.72%** | `customers with >=2 post-launch night orders / customers with >=1` |
| 9 | Refund rate: night vs day | Night **2.72%**; day **1.81%** | `abs(refund gmv) / delivered gmv`, assigned to original order's day part |
| 10 | Duplicate order rows removed | **3,702** | Duplicate `order_id` + `status` raw-record count before deduplication |
| 11 | Raw rows stamped UTC | **102,224** | `created_at` ends with `Z` |
| 12 | Experiment night orders per assigned user | Free delivery **0.7467**; control **0.6501**; lift **14.85%** | Post-launch night delivered orders / all assigned users, including zero-order users |

### Q2: net GMV since launch

| Rank | City | Delivered GMV | Refunds | Net GMV |
|---:|---|---:|---:|---:|
| 1 | Bengaluru | INR 32,768,928.70 | INR 645,156.96 | INR 32,123,771.74 |
| 2 | Mumbai | INR 29,750,190.00 | INR 586,162.51 | INR 29,164,027.49 |
| 3 | Gurugram | INR 17,351,666.92 | INR 334,294.26 | INR 17,017,372.66 |
| 4 | Hyderabad | INR 17,133,019.82 | INR 317,167.30 | INR 16,815,852.52 |

### Q6: contribution margin detail

| Day part | Delivered orders | Contribution margin | CM per order |
|---|---:|---:|---:|
| Night | 29,343 | INR -631,513.43 | INR -21.52 |
| Day | 144,383 | INR 14,030,313.76 | INR 97.17 |

Formula per delivered order before night-store overhead: `22% * (GMV - discount) + delivery_fee - rider_cost_for_IST_hour - INR 7 packaging`. Night CM additionally subtracts `INR 2,300 * enabled stores * 56 nights`, including store-nights with no orders. Refunds are not reversed in Q6 because the provided contribution-margin formula defines revenue for delivered orders but gives no refund-reversal rule.

### Q12: experiment detail

| Experiment group | Assigned users | Night orders | Night orders per assigned user |
|---|---:|---:|---:|
| control | 20,902 | 13,589 | 0.6501 |
| free_delivery | 21,098 | 15,754 | 0.7467 |

## Decision interpretation

The free-delivery group placed an estimated **2,038** more night orders than it would have at the control group's rate. The difference is **0.0966 orders per assigned user** (95% CI: **0.0670 to 0.1262**; Welch p-value **1.66e-10**). This is strong evidence of a real usage lift if the assignment was randomized and groups were comparable before launch.

However, night contribution is **negative**, with **Hyderabad** worst at **INR -52.14** per order. Do not scale free delivery unchanged: first test a minimum basket, targeted cities/hours, or a smaller subsidy, and require incremental contribution margin to be non-negative. The strong **85.72%** night repeat rate and better night on-time rate are encouraging retention and service-quality signals, but they do not offset the fixed night-store cost by themselves.

## Reproduction

Run `python analyze_night_owl.py` from the project root. The analysis script contains every transformation and calculation used here; it never modifies the supplied raw files.
