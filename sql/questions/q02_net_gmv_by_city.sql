-- Q2. Net delivered GMV by city since the night-launch start.
WITH delivered AS (
    SELECT city, SUM(gmv) AS delivered_gmv
    FROM orders_enriched
    WHERE is_post_launch = 1
    GROUP BY city
), refunded AS (
    SELECT city, SUM(refund_amount) AS refunded_gmv
    FROM refunds_enriched
    WHERE is_post_launch = 1
    GROUP BY city
)
SELECT d.city,
       d.delivered_gmv,
       COALESCE(r.refunded_gmv, 0) AS refunded_gmv,
       d.delivered_gmv - COALESCE(r.refunded_gmv, 0) AS net_gmv
FROM delivered AS d
LEFT JOIN refunded AS r USING (city)
ORDER BY net_gmv DESC;
