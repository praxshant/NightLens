-- Q5. On-time delivery rate by IST day part.
SELECT day_part,
       100.0 * AVG(on_time) AS on_time_pct
FROM orders_enriched
WHERE is_post_launch = 1
GROUP BY day_part
ORDER BY day_part;
