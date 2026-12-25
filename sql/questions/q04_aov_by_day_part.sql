-- Q4. Average delivered GMV per order by IST day part.
SELECT day_part,
       COUNT(*) AS delivered_orders,
       AVG(gmv) AS average_order_value
FROM orders_enriched
WHERE is_post_launch = 1
GROUP BY day_part
ORDER BY day_part;
