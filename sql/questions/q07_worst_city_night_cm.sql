-- Q7. City with the most-negative night contribution per order under Q6 accounting.
WITH city_orders AS (
    SELECT city,
           COUNT(*) AS orders,
           SUM(cm_before_refund) AS variable_contribution
    FROM orders_enriched
    WHERE is_post_launch = 1 AND is_night = 1
    GROUP BY city
), city_fixed AS (
    SELECT city, SUM(fixed_night_store_cost) AS fixed_cost
    FROM store_night_calendar
    GROUP BY city
)
SELECT o.city,
       o.orders,
       (o.variable_contribution - f.fixed_cost) / o.orders AS night_cm_per_order
FROM city_orders AS o
JOIN city_fixed AS f USING (city)
ORDER BY night_cm_per_order ASC
LIMIT 1;
