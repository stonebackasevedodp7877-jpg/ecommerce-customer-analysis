# Online Store Customer Analysis: Repeat Buyers, Cohorts and RFM (Python + SQL)

An online bike store wants to know **who its customers are, whether they come back, and where its growth came from**. This project answers that with **pandas** on three years of orders (26,745 orders, 17,959 customers, June 2022 to May 2025): monthly trends, repeat customers, cohort retention, RFM customer segments and revenue concentration. **Every headline number is computed a second time in SQL (SQLite) and compared automatically: 59 of 59 checks match** ([`results/cross_check.txt`](results/cross_check.txt)).

The data is Microsoft's public **AdventureWorks** sample, a **fictional** bike company (see [Data](#data)).

## Key findings

| # | Finding | Number |
|---|---|---|
| 1 | Revenue nearly **tripled** in the third year | Y3 $16.39M vs Y2 $5.83M (+181%); orders 21,278 vs 3,259 |
| 2 | Year 2 sold **more bikes for less money**: cheaper models pulled the average bike price down | bikes sold +48% (2,208 to 3,259), average bike price $3,198 to $1,787, revenue -17.5% |
| 3 | The jump came after **accessories and clothing went on sale in May 2024**. Bikes still bring most of the money, but most orders are now small add-on orders | Y3: bikes = 94.0% of revenue, yet 54.3% of orders have no bike |
| 4 | Small items bring customers **back**. Before May 2024 almost nobody came back within 6 months | came back within 180 days: 3.1% before, 16.3% after; 20.6% if the first order had no bike vs 5.8% with a bike |
| 5 | Old customers returned once there was something new to buy | 4,644 of 5,126 pre-May-2024 customers (90.6%) ordered again from May 2024 on |
| 6 | 37.0% of customers ordered 2+ times; their 2nd and later orders bring 37.0% of revenue | median 380 days from 1st to 2nd order |
| 7 | **Champions** (recent, repeat, top-40% spend) are 18.1% of customers but **49.9% of revenue** | 3,242 customers, $14.61M |
| 8 | **At Risk**: 2,074 repeat customers with no order in 6 months hold **26.5% of revenue** | $7.75M, average spend $3,735 |
| 9 | Revenue is concentrated | top 20% of customers = 65.3% of revenue; 28.6% of customers = 80% |
| 10 | Two markets carry the store | United States 32.0%, Australia 30.9% of revenue |

![Monthly revenue and orders](charts/01_monthly_trend.png)

### Recommendations

1. **Win back the At Risk group first.** 2,074 people who already bought twice and spent $3,735 on average have gone quiet for 6+ months. A reminder with accessories for the bike they own costs little.
2. **Follow every bike sale with an accessory offer.** Bike-first customers came back within 180 days only 5.8% of the time, against 20.6% for customers who started with a small item.
3. **Protect the Champions** (half of revenue): early access, free shipping, service reminders.
4. **Watch the average order value.** It fell from $3,198 (Y1) to $770 (Y3) as small orders grew; total revenue still rose, but margins and shipping cost per order should be checked (cost data is not in this dataset).

## Charts

| | |
|---|---|
| ![New vs returning](charts/02_new_vs_returning.png) | ![Came back within 180 days](charts/06_repeat_within_180_days.png) |
| ![RFM segments](charts/04_rfm_segments.png) | ![Pareto](charts/05_pareto.png) |

![Cohort retention](charts/03_cohort_retention.png)

**How to read the cohort chart:** each row is the group of customers whose first order was in that month; each column is "N months later"; the color is the share of that group who ordered in that month. The diagonal band is a calendar effect: customers of every older cohort came back in the same months, right after accessories went on sale. Cohorts from May 2024 on return earlier but at low monthly rates (month 1: 2.8%, month 3: 3.7%, month 6: 3.7%).

## Tools

- **Python 3**: pandas (groupby, pivot tables, period math, cumulative sums), NumPy, matplotlib
- **SQL (SQLite)**: CTEs, window functions, views, `CASE`, date math with `julianday`
- No database server needed: SQLite comes with Python.

## Repository layout

```
python/download_data.py   download the 7 raw tables from Microsoft's GitHub
python/clean_data.py      11 quality checks, keep online orders, 36-month window -> data/clean/
python/analysis.py        all analysis in pandas -> results/*.csv, key_numbers.json, analysis_summary.txt
python/make_charts.py     6 charts -> charts/
python/cross_check.py     load into SQLite, run sql/, compare with pandas -> results/cross_check.txt
sql/01_schema.sql         tables with keys and CHECK constraints
sql/02_customer_views.sql order numbering per customer, RFM scores and segments
sql/03_key_numbers.sql    every headline number in SQL
sql/04_monthly_trend.sql  month-by-month table in SQL
data/clean/               orders.csv.gz (26,745 rows), order_lines.csv.gz (58,342 rows); gzip-compressed CSV, pandas reads them directly
results/                  every table behind the findings
docs/data_dictionary.md   every column, its type and meaning
```

## Run it

```bash
pip install -r requirements.txt
bash run_project.sh        # download, clean, analyze, chart, cross-check (about 10 seconds after the download)
```

## Data

- **Source:** Microsoft SQL Server Samples, AdventureWorks OLTP install script, [github.com/microsoft/sql-server-samples](https://github.com/microsoft/sql-server-samples/tree/master/samples/databases/adventure-works/oltp-install-script), **MIT License**, Copyright (c) Microsoft Corporation. License text: [`NOTICE.md`](NOTICE.md).
- AdventureWorks is a **made-up company**. The patterns (for example, almost no repeat buyers in year 1) are cleaner than real life, so the findings show the method, not facts about a real store.
- 7 raw tables (31,465 orders, 121,317 order lines, 19,820 customers, products, categories, territories). `python/download_data.py` downloads them; they are not stored in this repository.
- **Kept:** online orders only (`OnlineOrderFlag = 1`), all placed by individual customers. The other 3,806 orders come from bike shops through sales reps, a different business.
- **Window:** 36 full months, **2022-06-01 to 2025-05-31**. Left out: May 2022 (orders on only 2 days, 9 orders) and June 2025 (905 orders with **no bikes at all**, after every earlier month sold at least $358,878 of bikes, so the month looks like an incomplete export).
- **Revenue** = `SubTotal`, what the products sold for, before tax and shipping, in US dollars.
- 11 data quality checks on the raw tables (duplicate keys, orphan lines, line totals = quantity x price, order totals = sum of lines, tax + freight, blanks): all pass. Details: [`results/data_quality.txt`](results/data_quality.txt). Columns: [`docs/data_dictionary.md`](docs/data_dictionary.md).

Inspiration: before building, I read similar public projects on the UCI Online Retail II dataset, such as [ParnazAli/online-retail-data-analysis](https://github.com/ParnazAli/online-retail-data-analysis) (MIT), for which analyses interviewers expect (RFM, cohorts, Pareto). All code here is my own.

## Method

| Question | How |
|---|---|
| Is the store growing? | monthly revenue, orders, average order value; three 12-month years compared |
| What drove the change? | revenue by product category; bikes sold and average bike price per year |
| Do customers come back? | share of customers with 2+ orders; revenue from 2nd+ orders; days from 1st to 2nd order |
| Is that a fair comparison? | "came back within 180 days", counted **only for customers who had 180 days left in the data** (first order on or before 2024-12-02), so late customers are not counted as "never came back" |
| How long do customers stay? | monthly cohort retention table (36 cohorts x up to 35 months) |
| Who matters most? | RFM scores and 5 segments (below); Pareto curve |

**RFM rules** (snapshot date 2025-06-01):

- **R (recency)**: days since the last order: 0-90 = 5, 91-180 = 4, 181-365 = 3, 366-730 = 2, older = 1. Fixed day bands, so a manager can read them.
- **F (frequency)**: number of orders, 5 or more = 5.
- **M (monetary)**: total spend split into 5 equal-size groups (`NTILE(5)`, ties broken by customer ID, same rule in pandas and SQL).

| Segment | Rule | Customers | Revenue share |
|---|---|---:|---:|
| Champions | 2+ orders, ordered in the last 180 days, M = 4-5 | 3,242 | 49.9% |
| Loyal, low spend | 2+ orders, ordered in the last 180 days, M = 1-3 | 1,320 | 0.6% |
| At Risk | 2+ orders, no order in the last 180 days | 2,074 | 26.5% |
| New | 1 order, in the last 180 days | 6,033 | 10.7% |
| One-time, gone quiet | 1 order, more than 180 days ago | 5,290 | 12.4% |

**Checking every number twice.** `python/analysis.py` computes the results in pandas. `sql/03_key_numbers.sql` and `sql/04_monthly_trend.sql` compute the same things in SQL with window functions (`ROW_NUMBER`, `NTILE`, running `SUM`), CTEs and a hand-written median. `python/cross_check.py` compares them: 57 headline numbers, all 288 cells of the monthly table, and the scores and segment of all 17,959 customers. Result: **59 of 59 checks PASS**.

## Limits

- Fictional data: use it to judge the method, not the business.
- No cost or margin data, so "profit" questions (for example, whether small orders pay for their shipping) cannot be answered.
- Customers whose real first order was in the 2 days of May 2022 that were left out are counted as new in a later month (at most 9 customers).
- Cohorts from 2025 have at most 4 months of history, so they count only toward the month-1 and month-3 averages.

## Author

**Iris Meng** · M.S. Computer Science, Alcorn State University (December 2026) · New Orleans, LA

[GitHub profile](https://github.com/stonebackasevedodp7877-jpg) · [Tableau Public](https://public.tableau.com/app/profile/shuchen.meng)

More of my projects:

- [Clinic Operations Analysis](https://github.com/stonebackasevedodp7877-jpg/clinic-data-analysis): MySQL, Python, query tuning
- [New Orleans 311 Analysis](https://github.com/stonebackasevedodp7877-jpg/nola-311-analysis): Python cleaning, MySQL, Excel
- [Pet Care Database Migration](https://github.com/stonebackasevedodp7877-jpg/petcare-db-migration): MySQL design, migration, reconciliation
- [New Orleans 311 Tableau Dashboard](https://github.com/stonebackasevedodp7877-jpg/nola-311-tableau-dashboard): Tableau
