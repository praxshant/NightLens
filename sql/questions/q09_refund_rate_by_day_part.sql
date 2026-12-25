-- Q9. Linked refund GMV as a share of delivered GMV by day part.
WITH delivered AS (
    SELECT day_part, SUM(gmv) AS delivered_gmv
    FROM orders_enriched
    WHERE is_post_launch = 1
    GROUP BY day_part
), refunded AS (
    SELECT day_part, SUM(refund_amount) AS refunded_gmv
    FROM refunds_enriched
    WHERE is_post_launch = 1
    GROUP BY day_part
)
SELECT d.day_part,
       100.0 * COALESCE(r.refunded_gmv, 0) / d.delivered_gmv AS refund_rate_pct
FROM delivered AS d
LEFT JOIN refunded AS r USING (day_part)
ORDER BY d.day_part;
