-- NightLens answer queries
--
-- These SQL queries document the answer-table logic after the reproducible
-- Python pipeline has materialized the named CSV marts.  Run them in a SQL
-- engine after loading those marts as tables.  `orders_enriched` is one clean
-- delivered row per order; `refunds_enriched` contains linked refund events.

-- Q1: delivered orders after cleaning.
SELECT COUNT(*) AS delivered_orders
FROM orders_enriched;

-- Q2: net GMV by city since launch.
WITH delivered AS (
    SELECT city, SUM(gmv) AS delivered_gmv
    FROM orders_enriched
    WHERE is_post_launch = TRUE
    GROUP BY city
), refunded AS (
    SELECT city, SUM(refund_amount) AS refunded_gmv
    FROM refunds_enriched
    WHERE is_post_launch = TRUE
    GROUP BY city
)
SELECT d.city, d.delivered_gmv - COALESCE(r.refunded_gmv, 0) AS net_gmv
FROM delivered d LEFT JOIN refunded r USING (city)
ORDER BY net_gmv DESC;

-- Q3-Q5: night share, AOV, and on-time rate using IST flags.
SELECT
    100.0 * AVG(CASE WHEN is_night THEN 1.0 ELSE 0.0 END) AS night_order_share_pct,
    day_part,
    AVG(gmv) AS average_order_value,
    100.0 * AVG(CASE WHEN on_time THEN 1.0 ELSE 0.0 END) AS on_time_pct
FROM orders_enriched
WHERE is_post_launch = TRUE
GROUP BY day_part;

-- Q6: fully allocated contribution margin per order by day part.
SELECT day_part,
       COUNT(*) AS orders,
       SUM(cm_before_refund - fixed_night_cost_allocated_to_order) / COUNT(*) AS cm_per_order
FROM orders_enriched
WHERE is_post_launch = TRUE
GROUP BY day_part;

-- Q7: city with the most negative night CM per order.
SELECT city,
       SUM(cm_before_refund - fixed_night_cost_allocated_to_order) / COUNT(*) AS night_cm_per_order
FROM orders_enriched
WHERE is_post_launch = TRUE AND is_night = TRUE
GROUP BY city
ORDER BY night_cm_per_order
LIMIT 1;

-- Q8: night repeat rate.
WITH night_customers AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM orders_enriched
    WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT 100.0 * AVG(CASE WHEN night_orders >= 2 THEN 1.0 ELSE 0.0 END) AS night_repeat_rate_pct
FROM night_customers;

-- Q9: refund GMV as a share of delivered GMV by day part.
WITH delivered AS (
    SELECT day_part, SUM(gmv) AS delivered_gmv
    FROM orders_enriched
    WHERE is_post_launch = TRUE
    GROUP BY day_part
), refunded AS (
    SELECT day_part, SUM(refund_amount) AS refunded_gmv
    FROM refunds_enriched
    WHERE is_post_launch = TRUE
    GROUP BY day_part
)
SELECT d.day_part, 100.0 * COALESCE(r.refunded_gmv, 0) / d.delivered_gmv AS refund_rate_pct
FROM delivered d LEFT JOIN refunded r USING (day_part);

-- Q10-Q11: cleaning audit fields are emitted by `src.clean`.
SELECT duplicate_event_rows_removed, utc_stamped_raw_rows
FROM data_audit;

-- Q12: experiment night orders per assigned customer, including zeros.
SELECT experiment_group,
       COUNT(*) AS assigned_users,
       SUM(post_night_orders) / COUNT(*) AS night_orders_per_assigned_user
FROM customer_experiment
GROUP BY experiment_group;
