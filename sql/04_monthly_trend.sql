-- Month by month: revenue, orders, active / new / returning customers, average order value
SELECT month,
       ROUND(SUM(revenue), 2)                                           AS revenue,
       COUNT(*)                                                         AS orders,
       COUNT(DISTINCT customer_id)                                      AS active_customers,
       COUNT(DISTINCT CASE WHEN month = first_month THEN customer_id END) AS new_customers,
       COUNT(DISTINCT CASE WHEN month > first_month THEN customer_id END) AS returning_customers,
       ROUND(SUM(CASE WHEN order_number = 1 THEN revenue ELSE 0 END), 2)  AS revenue_first_orders,
       ROUND(SUM(CASE WHEN order_number > 1 THEN revenue ELSE 0 END), 2)  AS revenue_repeat_orders,
       ROUND(SUM(revenue) / COUNT(*), 2)                                AS avg_order_value
FROM v_orders
GROUP BY month
ORDER BY month;
