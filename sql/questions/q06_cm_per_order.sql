-- Q6. Competition-formula contribution per order by day part.
-- Night fixed costs include every enabled store-night, including nights with zero orders.
WITH night AS (
    SELECT COUNT(*) AS orders,
           SUM(cm_before_refund) AS variable_contribution
    FROM orders_enriched
    WHERE is_post_launch = 1 AND is_night = 1
), day AS (
    SELECT COUNT(*) AS orders,
           SUM(cm_before_refund) AS contribution
    FROM orders_enriched
    WHERE is_post_launch = 1 AND is_night = 0
), night_fixed AS (
    SELECT SUM(fixed_night_store_cost) AS fixed_cost
    FROM store_night_calendar
)
SELECT 'night' AS day_part,
       n.orders,
       n.variable_contribution - f.fixed_cost AS contribution_margin,
       (n.variable_contribution - f.fixed_cost) / n.orders AS cm_per_order
FROM night AS n CROSS JOIN night_fixed AS f
UNION ALL
SELECT 'day' AS day_part,
       d.orders,
       d.contribution,
       d.contribution / d.orders AS cm_per_order
FROM day AS d;
