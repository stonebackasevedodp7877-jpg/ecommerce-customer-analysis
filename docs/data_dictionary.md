# Data dictionary

Both clean tables are written by `python/clean_data.py` from Microsoft's AdventureWorks sample (fictional company).
Money is in US dollars. Window: 2022-06-01 to 2025-05-31, online orders only.

## data/clean/orders.csv.gz (26,745 rows, one per order)

| Column | Type | Meaning | Raw source |
|---|---|---|---|
| order_id | integer, unique | order number | SalesOrderHeader.SalesOrderID |
| order_date | date (YYYY-MM-DD) | day the order was placed | SalesOrderHeader.OrderDate |
| customer_id | integer | the customer (a person; 17,959 different customers) | SalesOrderHeader.CustomerID |
| territory | text | sales territory, e.g. Southwest, Australia | SalesTerritory.Name |
| country | text | 2-letter country code (US, AU, GB, DE, FR, CA) | SalesTerritory.CountryRegionCode |
| region_group | text | North America, Europe or Pacific | SalesTerritory.Group |
| revenue | decimal | products sold, before tax and shipping (= sum of its line totals) | SalesOrderHeader.SubTotal |
| tax | decimal | tax charged | SalesOrderHeader.TaxAmt |
| freight | decimal | shipping charged | SalesOrderHeader.Freight |
| n_lines | integer | number of product lines in the order | count of SalesOrderDetail rows |
| has_bikes | 0/1 | 1 if the order has at least one bike | from order lines + product category |
| has_accessories | 0/1 | 1 if the order has at least one accessory | same |
| has_clothing | 0/1 | 1 if the order has at least one clothing item | same |

## data/clean/order_lines.csv.gz (58,342 rows, one per product line)

| Column | Type | Meaning | Raw source |
|---|---|---|---|
| order_id | integer | the order this line belongs to | SalesOrderDetail.SalesOrderID |
| line_id | integer | line number (unique with order_id) | SalesOrderDetail.SalesOrderDetailID |
| product_id | integer | product | SalesOrderDetail.ProductID |
| product_name | text | e.g. "Road-150 Red, 48" | Product.Name |
| category | text | Bikes, Accessories or Clothing | ProductCategory.Name |
| subcategory | text | e.g. Road Bikes, Helmets, Jerseys | ProductSubcategory.Name |
| quantity | integer > 0 | units | SalesOrderDetail.OrderQty |
| unit_price | decimal | price per unit (no discounts in the online orders) | SalesOrderDetail.UnitPrice |
| line_total | decimal | quantity x unit price | SalesOrderDetail.LineTotal |

## Fields made during the analysis

| Field | Meaning |
|---|---|
| month | order month, YYYY-MM |
| order_number | 1 for a customer's first order in the window, 2 for the second, ... |
| first_month (cohort) | month of the customer's first order |
| period | Y1 = Jun 2022-May 2023, Y2 = Jun 2023-May 2024, Y3 = Jun 2024-May 2025 |
| recency_days | days from the last order to the snapshot date 2025-06-01 |
| frequency | number of orders |
| monetary | total revenue from the customer |
| r_score, f_score, m_score | RFM scores 1-5 (rules in the README) |
| segment | Champions, Loyal low spend, At Risk, New, One-time gone quiet |
