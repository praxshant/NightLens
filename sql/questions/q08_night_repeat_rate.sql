-- Q8. Share of post-launch night customers with at least two delivered night orders.
WITH night_customer_orders AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM orders_enriched
    WHERE is_post_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT 100.0 * AVG(CASE WHEN night_orders >= 2 THEN 1.0 ELSE 0.0 END) AS night_repeat_rate_pct
FROM night_customer_orders;
