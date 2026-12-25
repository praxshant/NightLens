-- Q3. Share of post-launch delivered orders placed from 00:00 through 03:59 IST.
SELECT 100.0 * AVG(is_night) AS night_order_share_pct
FROM orders_enriched
WHERE is_post_launch = 1;
