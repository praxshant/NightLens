-- Q12. Post-launch night orders per randomized assigned customer, retaining zeros.
SELECT experiment_group,
       COUNT(*) AS assigned_users,
       SUM(post_night_orders) AS night_orders,
       1.0 * SUM(post_night_orders) / COUNT(*) AS night_orders_per_assigned_user
FROM customer_experiment
GROUP BY experiment_group
ORDER BY experiment_group;
