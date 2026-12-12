-- Every headline number of the project, computed in SQL.
-- Each query returns rows of (metric, value); python/cross_check.py compares them with the pandas results.

-- 1. Overview
SELECT 'total_revenue', ROUND(SUM(revenue), 2) FROM orders
UNION ALL SELECT 'total_orders', COUNT(*) FROM orders
UNION ALL SELECT 'total_customers', COUNT(DISTINCT customer_id) FROM orders
UNION ALL SELECT 'avg_order_value', ROUND(SUM(revenue) / COUNT(*), 2) FROM orders
UNION ALL SELECT 'orders_per_customer', ROUND(1.0 * COUNT(*) / COUNT(DISTINCT customer_id), 3) FROM orders;

-- 2. Three 12-month years
SELECT 'revenue_' || period, ROUND(SUM(revenue), 2) FROM v_orders GROUP BY period
UNION ALL SELECT 'orders_' || period, COUNT(*) FROM v_orders GROUP BY period
UNION ALL SELECT 'aov_' || period, ROUND(SUM(revenue) / COUNT(*), 2) FROM v_orders GROUP BY period;

-- best month
SELECT 'best_month', month FROM (SELECT month, SUM(revenue) AS r FROM v_orders GROUP BY month ORDER BY r DESC LIMIT 1)
UNION ALL
SELECT 'best_month_revenue', ROUND(r, 2) FROM (SELECT month, SUM(revenue) AS r FROM v_orders GROUP BY month ORDER BY r DESC LIMIT 1);

-- 3. Product mix in year 3
SELECT 'y3_bike_revenue_share_pct',
       ROUND(100.0 * SUM(CASE WHEN l.category = 'Bikes' THEN l.line_total END) / SUM(l.line_total), 1)
FROM order_lines l JOIN v_orders o ON o.order_id = l.order_id
WHERE o.period = 'Y3'
UNION ALL
SELECT 'y3_orders_without_bike_pct', ROUND(100.0 * SUM(has_bikes = 0) / COUNT(*), 1)
FROM v_orders WHERE period = 'Y3';

-- bikes sold and average price per bike, by year
SELECT 'bike_units_' || o.period, SUM(l.quantity)
FROM order_lines l JOIN v_orders o ON o.order_id = l.order_id WHERE l.category = 'Bikes' GROUP BY o.period
UNION ALL
SELECT 'avg_bike_price_' || o.period, ROUND(SUM(l.line_total) / SUM(l.quantity), 2)
FROM order_lines l JOIN v_orders o ON o.order_id = l.order_id WHERE l.category = 'Bikes' GROUP BY o.period;

-- 4. Repeat customers
WITH per_customer AS (SELECT customer_id, COUNT(*) AS n FROM orders GROUP BY customer_id)
SELECT 'repeat_customers', SUM(n >= 2) FROM per_customer
UNION ALL
SELECT 'repeat_customer_pct', ROUND(100.0 * SUM(n >= 2) / COUNT(*), 1) FROM per_customer;

SELECT 'repeat_order_revenue', ROUND(SUM(CASE WHEN order_number > 1 THEN revenue END), 2) FROM v_orders
UNION ALL
SELECT 'repeat_order_revenue_pct',
       ROUND(100.0 * SUM(CASE WHEN order_number > 1 THEN revenue END) / SUM(revenue), 1) FROM v_orders;

-- median days from first to second order (SQLite has no MEDIAN, so take the middle row(s))
WITH gaps AS (
    SELECT julianday(s.order_date) - julianday(f.order_date) AS days
    FROM v_orders f JOIN v_orders s ON s.customer_id = f.customer_id
    WHERE f.order_number = 1 AND s.order_number = 2
), ranked AS (
    SELECT days, ROW_NUMBER() OVER (ORDER BY days) AS rn, COUNT(*) OVER () AS n FROM gaps
)
SELECT 'median_days_to_second_order', AVG(days) FROM ranked WHERE rn IN ((n + 1) / 2, (n + 2) / 2);

-- came back within 180 days, only for customers whose first order left them 180 days in the data
WITH firsts AS (
    SELECT f.customer_id, f.order_date AS first_date, f.has_bikes, f.first_month,
           s.order_date AS second_date
    FROM v_orders f LEFT JOIN v_orders s ON s.customer_id = f.customer_id AND s.order_number = 2
    WHERE f.order_number = 1 AND f.order_date <= date('2025-05-31', '-180 days')
), flagged AS (
    SELECT *, CASE WHEN second_date IS NOT NULL
                    AND julianday(second_date) - julianday(first_date) <= 180 THEN 1 ELSE 0 END AS back
    FROM firsts
)
SELECT 'repeat180_before_launch_pct', ROUND(100.0 * AVG(back), 1) FROM flagged WHERE first_month < '2024-05'
UNION ALL
SELECT 'repeat180_after_launch_pct', ROUND(100.0 * AVG(back), 1) FROM flagged WHERE first_month >= '2024-05'
UNION ALL
SELECT 'repeat180_first_bike_pct', ROUND(100.0 * AVG(back), 1) FROM flagged
WHERE first_month >= '2024-05' AND has_bikes = 1
UNION ALL
SELECT 'repeat180_first_nobike_pct', ROUND(100.0 * AVG(back), 1) FROM flagged
WHERE first_month >= '2024-05' AND has_bikes = 0;

-- customers from before the accessories launch (May 2024) who ordered again after it
WITH old AS (SELECT DISTINCT customer_id FROM v_orders WHERE first_month < '2024-05'),
     back AS (SELECT DISTINCT customer_id FROM v_orders
              WHERE customer_id IN (SELECT customer_id FROM old) AND month >= '2024-05')
SELECT 'pre_launch_customers', COUNT(*) FROM old
UNION ALL SELECT 'pre_launch_customers_back_after_launch', COUNT(*) FROM back
UNION ALL SELECT 'pre_launch_customers_back_pct',
                 ROUND(100.0 * (SELECT COUNT(*) FROM back) / (SELECT COUNT(*) FROM old), 1);

-- 5. Cohort retention: share of each month's new customers who buy again exactly k months later,
--    averaged over the cohorts that have month k inside the data
WITH idx AS (
    SELECT DISTINCT customer_id,
           (CAST(substr(first_month, 1, 4) AS INT) * 12 + CAST(substr(first_month, 6, 2) AS INT)) AS c_idx,
           (CAST(substr(month, 1, 4) AS INT) * 12 + CAST(substr(month, 6, 2) AS INT))             AS m_idx,
           first_month
    FROM v_orders
), sizes AS (
    SELECT first_month, c_idx, COUNT(*) AS size FROM idx WHERE m_idx = c_idx GROUP BY first_month, c_idx
), ks AS (SELECT 1 AS k UNION ALL SELECT 3 UNION ALL SELECT 6 UNION ALL SELECT 12),
cells AS (
    SELECT s.first_month, ks.k,
           1.0 * (SELECT COUNT(*) FROM idx i WHERE i.first_month = s.first_month AND i.m_idx = s.c_idx + ks.k)
               / s.size AS rate
    FROM sizes s CROSS JOIN ks
    WHERE s.c_idx + ks.k <= 2025 * 12 + 5          -- the cell must lie inside the data (last month May 2025)
)
SELECT 'retention_m' || k || '_before_launch_pct', ROUND(100.0 * AVG(rate), 1)
FROM cells WHERE first_month < '2024-05' GROUP BY k
UNION ALL
SELECT 'retention_m' || k || '_after_launch_pct', ROUND(100.0 * AVG(rate), 1)
FROM cells WHERE first_month >= '2024-05' AND k IN (1, 3, 6) GROUP BY k;

-- 6. RFM segments
SELECT 'seg_' || CASE segment WHEN 'Champions' THEN 'champions' WHEN 'Loyal, low spend' THEN 'loyal'
                              WHEN 'At Risk' THEN 'at_risk' WHEN 'New' THEN 'new'
                              ELSE 'one_time' END || '_customers', COUNT(*)
FROM v_customer_rfm GROUP BY segment
UNION ALL
SELECT 'seg_' || CASE segment WHEN 'Champions' THEN 'champions' WHEN 'Loyal, low spend' THEN 'loyal'
                              WHEN 'At Risk' THEN 'at_risk' WHEN 'New' THEN 'new'
                              ELSE 'one_time' END || '_revenue', ROUND(SUM(monetary), 2)
FROM v_customer_rfm GROUP BY segment;

-- 7. Revenue concentration
WITH ranked AS (
    SELECT monetary,
           ROW_NUMBER() OVER (ORDER BY monetary DESC, customer_id) AS rn,
           COUNT(*) OVER ()                                          AS n,
           SUM(monetary) OVER (ORDER BY monetary DESC, customer_id) / SUM(monetary) OVER () AS cum_share
    FROM v_customer_rfm
)
SELECT 'top20pct_customers_revenue_pct',
       ROUND(100.0 * SUM(CASE WHEN rn <= CAST(ROUND(n * 0.2) AS INT) THEN monetary END) / SUM(monetary), 1)
FROM ranked
UNION ALL
SELECT 'customers_for_80pct_revenue_pct', ROUND(100.0 * MIN(rn) / MAX(n), 1) FROM ranked WHERE cum_share >= 0.8;

-- 8. Top country
SELECT 'top_country', country FROM (SELECT country, SUM(revenue) r FROM orders GROUP BY country ORDER BY r DESC LIMIT 1)
UNION ALL
SELECT 'top_country_revenue_pct',
       ROUND(100.0 * (SELECT MAX(r) FROM (SELECT SUM(revenue) r FROM orders GROUP BY country)) / SUM(revenue), 1)
FROM orders;
