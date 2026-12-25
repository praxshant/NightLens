# Verified answers to the 12 business questions

All answers use the cleaned pipeline: source-mirror duplicates are collapsed by `order_id + status`, test events are excluded, city aliases are standardized, Z timestamps are converted from UTC to IST, and refunds are linked through the parent ID before the `-R` suffix.

| # | Question | Answer | Calculation / executable query |
|---:|---|---|---|
| 1 | Delivered orders after cleaning | **316,981** | [`q01_delivered_orders.sql`](../sql/questions/q01_delivered_orders.sql) |
| 2 | Net GMV by city since launch | Ranked below | [`q02_net_gmv_by_city.sql`](../sql/questions/q02_net_gmv_by_city.sql) |
| 3 | Night-order share | **16.89%** | [`q03_night_order_share.sql`](../sql/questions/q03_night_order_share.sql) |
| 4 | AOV: night vs day | Night **INR 475.08**; day **INR 575.30** | [`q04_aov_by_day_part.sql`](../sql/questions/q04_aov_by_day_part.sql) |
| 5 | On-time %: night vs day | Night **80.31%**; day **66.58%** | [`q05_on_time_by_day_part.sql`](../sql/questions/q05_on_time_by_day_part.sql) |
| 6 | CM per order: night vs day | Night **INR -21.52**; day **INR 97.17** | [`q06_cm_per_order.sql`](../sql/questions/q06_cm_per_order.sql) |
| 7 | Most-negative night CM per order | **Hyderabad: INR -52.14** | [`q07_worst_city_night_cm.sql`](../sql/questions/q07_worst_city_night_cm.sql) |
| 8 | Night repeat rate | **85.72%** | [`q08_night_repeat_rate.sql`](../sql/questions/q08_night_repeat_rate.sql) |
| 9 | Refund rate: night vs day | Night **2.72%**; day **1.81%** | [`q09_refund_rate_by_day_part.sql`](../sql/questions/q09_refund_rate_by_day_part.sql) |
| 10 | Duplicate order rows removed | **3,702** | [`q10_duplicate_events_removed.sql`](../sql/questions/q10_duplicate_events_removed.sql) |
| 11 | Raw UTC-stamped rows | **102,224** | [`q11_utc_timestamped_rows.sql`](../sql/questions/q11_utc_timestamped_rows.sql) |
| 12 | Night orders per assigned user | Free delivery **0.7467**; control **0.6501**; lift **14.85%** | [`q12_experiment_night_orders.sql`](../sql/questions/q12_experiment_night_orders.sql) |

## Q2: net GMV by city

| Rank | City | Delivered GMV | Refunds | Net GMV |
|---:|---|---:|---:|---:|
| 1 | Bengaluru | INR 32,768,928.70 | INR 645,156.96 | INR 32,123,771.74 |
| 2 | Mumbai | INR 29,750,190.00 | INR 586,162.51 | INR 29,164,027.49 |
| 3 | Gurugram | INR 17,351,666.92 | INR 334,294.26 | INR 17,017,372.66 |
| 4 | Hyderabad | INR 17,133,019.82 | INR 317,167.30 | INR 16,815,852.52 |

## Q6 assumptions

`CM before fixed cost = 22% * (GMV - discount) + delivery fee - rider cost by IST hour - INR 7 packaging`.
Every night-enabled store receives INR 2,300 for each post-launch calendar night, including nights without orders. The supplied Q6 formula does not prescribe a refund-reversal treatment, so Q6 is shown before refund reversal; the dashboard's decision metric separately includes a documented refund-margin reversal.

Run `python -m sql.run_answers` after rebuilding the marts to execute all twelve linked queries in SQLite and regenerate `reports/sql_query_results.md`.
