-- Reusable views: each order numbered per customer, and one row per customer with RFM scores.
-- Same rules as python/analysis.py, written again in SQL so every number can be checked twice.
DROP VIEW IF EXISTS v_orders;
DROP VIEW IF EXISTS v_customer_rfm;

-- order_number 1 = the customer's first order in the window
CREATE VIEW v_orders AS
SELECT o.*,
       substr(o.order_date, 1, 7)                                     AS month,
       ROW_NUMBER() OVER (PARTITION BY o.customer_id
                          ORDER BY o.order_date, o.order_id)           AS order_number,
       substr(MIN(o.order_date) OVER (PARTITION BY o.customer_id), 1, 7) AS first_month,
       CASE WHEN o.order_date BETWEEN '2022-06-01' AND '2023-05-31' THEN 'Y1'
            WHEN o.order_date BETWEEN '2023-06-01' AND '2024-05-31' THEN 'Y2'
            WHEN o.order_date BETWEEN '2024-06-01' AND '2025-05-31' THEN 'Y3' END AS period
FROM orders o;

-- RFM: snapshot date 2025-06-01
--   R = fixed day bands, F = number of orders (5+ = 5), M = NTILE(5) by total spend (ties broken by customer_id)
CREATE VIEW v_customer_rfm AS
WITH c AS (
    SELECT customer_id,
           CAST(julianday('2025-06-01') - julianday(MAX(order_date)) AS INTEGER) AS recency_days,
           COUNT(*)                     AS frequency,
           ROUND(SUM(revenue), 2)       AS monetary
    FROM orders
    GROUP BY customer_id
), s AS (
    SELECT c.*,
           CASE WHEN recency_days <= 90  THEN 5
                WHEN recency_days <= 180 THEN 4
                WHEN recency_days <= 365 THEN 3
                WHEN recency_days <= 730 THEN 2
                ELSE 1 END                                        AS r_score,
           MIN(frequency, 5)                                      AS f_score,
           NTILE(5) OVER (ORDER BY monetary, customer_id)         AS m_score
    FROM c
)
SELECT s.*,
       CASE WHEN frequency >= 2 AND r_score >= 4 AND m_score >= 4 THEN 'Champions'
            WHEN frequency >= 2 AND r_score >= 4                  THEN 'Loyal, low spend'
            WHEN frequency >= 2                                   THEN 'At Risk'
            WHEN r_score >= 4                                     THEN 'New'
            ELSE 'One-time, gone quiet' END                       AS segment
FROM s;
