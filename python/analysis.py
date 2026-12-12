"""Step 2: the customer and sales analysis, in pandas.

Reads   data/clean/orders.csv.gz, data/clean/order_lines.csv.gz
Writes  results/*.csv               tables behind every chart and finding
        results/key_numbers.json    every headline number (checked again in SQL by cross_check.py)
        results/analysis_summary.txt the findings in plain text
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CLEAN, RESULTS = ROOT / "data" / "clean", ROOT / "results"

SNAPSHOT = pd.Timestamp("2025-06-01")      # the day after the last day in the analysis window
WINDOW_END = pd.Timestamp("2025-05-31")
LAUNCH_MONTH = "2024-05"                   # first month with accessories and clothing on sale
PERIODS = {                                # three 12-month years inside the 36-month window
    "Y1 (Jun 2022-May 2023)": ("2022-06-01", "2023-05-31"),
    "Y2 (Jun 2023-May 2024)": ("2023-06-01", "2024-05-31"),
    "Y3 (Jun 2024-May 2025)": ("2024-06-01", "2025-05-31"),
}


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    orders = pd.read_csv(CLEAN / "orders.csv.gz", parse_dates=["order_date"])
    lines = pd.read_csv(CLEAN / "order_lines.csv.gz")
    orders["month"] = orders["order_date"].dt.to_period("M")
    orders = orders.sort_values(["customer_id", "order_date", "order_id"])
    orders["order_number"] = orders.groupby("customer_id").cumcount() + 1   # 1 = the customer's first order
    first = orders.groupby("customer_id")["order_date"].transform("min")
    orders["first_month"] = first.dt.to_period("M")
    return orders, lines


def period_of(dates: pd.Series) -> pd.Series:
    out = pd.Series(pd.NA, index=dates.index, dtype="object")
    for name, (a, b) in PERIODS.items():
        out[dates.between(a, b)] = name
    return out


def monthly_table(orders: pd.DataFrame) -> pd.DataFrame:
    g = orders.groupby("month")
    m = pd.DataFrame({
        "revenue": g["revenue"].sum().round(2),
        "orders": g.size(),
        "active_customers": g["customer_id"].nunique(),
    })
    new = orders[orders["month"] == orders["first_month"]]
    ret = orders[orders["month"] > orders["first_month"]]
    m["new_customers"] = new.groupby("month")["customer_id"].nunique()
    m["returning_customers"] = ret.groupby("month")["customer_id"].nunique()
    m["revenue_first_orders"] = orders[orders["order_number"] == 1].groupby("month")["revenue"].sum().round(2)
    m["revenue_repeat_orders"] = orders[orders["order_number"] > 1].groupby("month")["revenue"].sum().round(2)
    m = m.fillna(0)
    m["avg_order_value"] = (m["revenue"] / m["orders"]).round(2)
    m.index = m.index.astype(str)
    return m.reset_index()


def rfm_table(orders: pd.DataFrame) -> pd.DataFrame:
    c = orders.groupby("customer_id").agg(last_order=("order_date", "max"),
                                         frequency=("order_id", "count"),
                                         monetary=("revenue", "sum")).reset_index()
    c["monetary"] = c["monetary"].round(2)
    c["recency_days"] = (SNAPSHOT - c["last_order"]).dt.days
    # R: fixed day bands a store manager can read. F: order count, 5+ capped at 5.
    c["r_score"] = np.select([c["recency_days"] <= 90, c["recency_days"] <= 180, c["recency_days"] <= 365,
                              c["recency_days"] <= 730], [5, 4, 3, 2], default=1)
    c["f_score"] = c["frequency"].clip(upper=5)
    # M: five equal-size groups by total spend (same rule as SQL NTILE(5); ties broken by customer_id)
    c = c.sort_values(["monetary", "customer_id"]).reset_index(drop=True)
    n = len(c)
    c["m_score"] = 0
    start = 0
    for k, part in enumerate(np.array_split(np.arange(n), 5), start=1):
        c.loc[part, "m_score"] = k
        start += len(part)
    # Segments: "recent" = ordered in the last 180 days (R score 4-5); "repeat" = 2+ orders.
    seg = np.select(
        [(c["frequency"] >= 2) & (c["r_score"] >= 4) & (c["m_score"] >= 4),
         (c["frequency"] >= 2) & (c["r_score"] >= 4),
         (c["frequency"] >= 2),
         (c["frequency"] == 1) & (c["r_score"] >= 4)],
        ["Champions", "Loyal, low spend", "At Risk", "New"], default="One-time, gone quiet")
    c["segment"] = seg
    return c.sort_values("customer_id").reset_index(drop=True)


def cohort_table(orders: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    active = orders[["customer_id", "first_month", "month"]].drop_duplicates(["customer_id", "month"]).copy()
    active["months_after"] = (active["month"] - active["first_month"]).apply(lambda x: x.n)
    counts = active.pivot_table(index="first_month", columns="months_after", values="customer_id",
                                aggfunc="nunique", fill_value=0)
    size = counts[0]
    rate = counts.div(size, axis=0)
    # blank out cells that lie after the end of the data
    last = pd.Period(WINDOW_END, "M")
    for cohort in rate.index:
        for k in rate.columns:
            if cohort + int(k) > last:
                rate.loc[cohort, k] = np.nan
                counts.loc[cohort, k] = np.nan
    rate.index = rate.index.astype(str)
    counts.index = counts.index.astype(str)
    return counts, rate


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    orders, lines = load()
    k: dict = {}                      # every headline number goes in here
    out: list[str] = []

    def say(text: str = "") -> None:
        print(text)
        out.append(text)

    # ---------------- 1. Overview
    k["total_revenue"] = round(orders["revenue"].sum(), 2)
    k["total_orders"] = int(len(orders))
    k["total_customers"] = int(orders["customer_id"].nunique())
    k["avg_order_value"] = round(k["total_revenue"] / k["total_orders"], 2)
    k["orders_per_customer"] = round(k["total_orders"] / k["total_customers"], 3)
    say("ONLINE STORE ANALYSIS - AdventureWorks sample data (fictional), Jun 2022 - May 2025")
    say("=" * 78)
    say(f"Revenue ${k['total_revenue']:,.2f} | {k['total_orders']:,} orders | {k['total_customers']:,} customers | "
        f"average order ${k['avg_order_value']:,.2f}")

    # ---------------- 2. Monthly trend and the three years
    monthly = monthly_table(orders)
    monthly.to_csv(RESULTS / "monthly_trend.csv", index=False)
    orders["period"] = period_of(orders["order_date"])
    yearly = orders.groupby("period").agg(revenue=("revenue", "sum"), orders=("order_id", "count"),
                                          customers=("customer_id", "nunique")).round(2)
    yearly["avg_order_value"] = (yearly["revenue"] / yearly["orders"]).round(2)
    yearly["revenue_growth_pct"] = (yearly["revenue"].pct_change() * 100).round(1)
    yearly["orders_growth_pct"] = (yearly["orders"].pct_change() * 100).round(1)
    yearly.to_csv(RESULTS / "yearly_summary.csv")
    for name, row in yearly.iterrows():
        k[f"revenue_{name[:2]}"] = round(row["revenue"], 2)
        k[f"orders_{name[:2]}"] = int(row["orders"])
        k[f"aov_{name[:2]}"] = round(row["avg_order_value"], 2)
    say("\n1. Three years side by side")
    say(yearly.to_string())
    best = monthly.loc[monthly["revenue"].idxmax()]
    k["best_month"], k["best_month_revenue"] = best["month"], round(best["revenue"], 2)
    say(f"Best month: {best['month']} with ${best['revenue']:,.2f}")

    # ---------------- 3. Product mix
    lines_p = lines.merge(orders[["order_id", "period"]], on="order_id")
    mix = lines_p.pivot_table(index="period", columns="category", values="line_total", aggfunc="sum",
                              fill_value=0).round(2)
    mix.to_csv(RESULTS / "category_by_year.csv")
    y3 = mix.loc["Y3 (Jun 2024-May 2025)"]
    k["y3_bike_revenue_share_pct"] = round(y3["Bikes"] / y3.sum() * 100, 1)
    y3_orders = orders[orders["period"] == "Y3 (Jun 2024-May 2025)"]
    k["y3_orders_without_bike_pct"] = round((y3_orders["has_bikes"] == 0).mean() * 100, 1)
    bikes = lines_p[lines_p["category"] == "Bikes"].groupby("period").agg(units=("quantity", "sum"),
                                                                           revenue=("line_total", "sum"))
    bikes["avg_price"] = (bikes["revenue"] / bikes["units"]).round(2)
    bikes.round(2).to_csv(RESULTS / "bikes_by_year.csv")
    for name, row in bikes.iterrows():
        k[f"bike_units_{name[:2]}"] = int(row["units"])
        k[f"avg_bike_price_{name[:2]}"] = round(row["avg_price"], 2)
    say("\n2. Revenue by product category and year")
    say(mix.to_string())
    say("Bikes sold and average price per bike:")
    say(bikes.round(2).to_string())
    say(f"In Y3, bikes are {k['y3_bike_revenue_share_pct']}% of revenue, but "
        f"{k['y3_orders_without_bike_pct']}% of orders have no bike in them.")

    # ---------------- 4. Repeat customers
    per_cust = orders.groupby("customer_id").size()
    k["repeat_customers"] = int((per_cust >= 2).sum())
    k["repeat_customer_pct"] = round(k["repeat_customers"] / k["total_customers"] * 100, 1)
    k["repeat_order_revenue"] = round(orders.loc[orders["order_number"] > 1, "revenue"].sum(), 2)
    k["repeat_order_revenue_pct"] = round(k["repeat_order_revenue"] / k["total_revenue"] * 100, 1)
    firsts = orders[orders["order_number"] == 1].set_index("customer_id")
    seconds = orders[orders["order_number"] == 2].set_index("customer_id")
    gap = (seconds["order_date"] - firsts.loc[seconds.index, "order_date"]).dt.days
    k["median_days_to_second_order"] = float(gap.median())
    # Fair comparison: only customers who had a full 180 days to come back.
    f = firsts[["order_date", "has_bikes"]].copy()
    f["second_date"] = seconds["order_date"]
    f["back_in_180"] = ((f["second_date"] - f["order_date"]).dt.days <= 180).astype(int)
    eligible = f[f["order_date"] <= WINDOW_END - pd.Timedelta(days=180)].copy()
    eligible["first_month"] = eligible["order_date"].dt.to_period("M").astype(str)
    eligible["group"] = np.where(eligible["first_month"] >= LAUNCH_MONTH,
                                 "first order May 2024 or later", "first order before May 2024")
    r180 = eligible.groupby("group")["back_in_180"].agg(["count", "sum", "mean"])
    r180["mean"] = (r180["mean"] * 100).round(1)
    r180.columns = ["customers", "came_back_within_180_days", "rate_pct"]
    r180.to_csv(RESULTS / "repeat_within_180_days.csv")
    k["repeat180_before_launch_pct"] = float(r180.loc["first order before May 2024", "rate_pct"])
    k["repeat180_after_launch_pct"] = float(r180.loc["first order May 2024 or later", "rate_pct"])
    after = eligible[eligible["group"] == "first order May 2024 or later"]
    by_first = after.groupby(np.where(after["has_bikes"] == 1, "first order had a bike", "first order had no bike"))[
        "back_in_180"].agg(["count", "mean"])
    by_first["mean"] = (by_first["mean"] * 100).round(1)
    by_first.columns = ["customers", "rate_pct"]
    by_first.to_csv(RESULTS / "repeat_by_first_order_type.csv")
    k["repeat180_first_bike_pct"] = float(by_first.loc["first order had a bike", "rate_pct"])
    k["repeat180_first_nobike_pct"] = float(by_first.loc["first order had no bike", "rate_pct"])
    old_cust = orders.loc[orders["first_month"].astype(str) < LAUNCH_MONTH, "customer_id"].unique()
    back = orders[orders["customer_id"].isin(old_cust) & (orders["month"].astype(str) >= LAUNCH_MONTH)]
    k["pre_launch_customers"] = int(len(old_cust))
    k["pre_launch_customers_back_after_launch"] = int(back["customer_id"].nunique())
    k["pre_launch_customers_back_pct"] = round(k["pre_launch_customers_back_after_launch"] / len(old_cust) * 100, 1)
    say("\n3. Repeat customers")
    say(f"{k['repeat_customers']:,} of {k['total_customers']:,} customers ordered 2+ times "
        f"({k['repeat_customer_pct']}%). Their 2nd and later orders bring {k['repeat_order_revenue_pct']}% "
        f"of revenue. Median gap from 1st to 2nd order: {k['median_days_to_second_order']:.0f} days.")
    say(f"Of the {k['pre_launch_customers']:,} customers who first bought before {LAUNCH_MONTH}, "
        f"{k['pre_launch_customers_back_after_launch']:,} ({k['pre_launch_customers_back_pct']}%) ordered again "
        f"in {LAUNCH_MONTH} or later.")
    say("Came back within 180 days (only customers with 180 days left in the data):")
    say(r180.to_string())
    say(by_first.to_string())

    # ---------------- 5. Cohort retention
    counts, rate = cohort_table(orders)
    counts.to_csv(RESULTS / "cohort_counts.csv")
    rate.round(4).to_csv(RESULTS / "cohort_retention.csv")
    before = rate[rate.index < LAUNCH_MONTH]
    after_c = rate[rate.index >= LAUNCH_MONTH]
    for m in [1, 3, 6]:
        k[f"retention_m{m}_before_launch_pct"] = round(before[m].mean() * 100, 1)
        k[f"retention_m{m}_after_launch_pct"] = round(after_c[m].mean() * 100, 1)
    k["retention_m12_before_launch_pct"] = round(before[12].mean() * 100, 1)
    say("\n4. Cohort retention (share of a month's new customers who order again N months later; "
        "simple average over cohorts)")
    say(f"Cohorts before {LAUNCH_MONTH}: month 1 {k['retention_m1_before_launch_pct']}%, month 3 "
        f"{k['retention_m3_before_launch_pct']}%, month 6 {k['retention_m6_before_launch_pct']}%")
    say(f"Cohorts from {LAUNCH_MONTH}: month 1 {k['retention_m1_after_launch_pct']}%, month 3 "
        f"{k['retention_m3_after_launch_pct']}%, month 6 {k['retention_m6_after_launch_pct']}%")

    # ---------------- 6. RFM segments
    rfm = rfm_table(orders)
    rfm.drop(columns=["last_order"]).to_csv(RESULTS / "rfm_customers.csv", index=False)
    order_seg = ["Champions", "Loyal, low spend", "At Risk", "New", "One-time, gone quiet"]
    seg = rfm.groupby("segment").agg(customers=("customer_id", "count"), revenue=("monetary", "sum"),
                                     avg_recency_days=("recency_days", "mean"),
                                     avg_orders=("frequency", "mean"), avg_spend=("monetary", "mean")).reindex(order_seg)
    seg["customers_pct"] = (seg["customers"] / seg["customers"].sum() * 100).round(1)
    seg["revenue_pct"] = (seg["revenue"] / seg["revenue"].sum() * 100).round(1)
    seg = seg.round(2)
    seg.to_csv(RESULTS / "rfm_segments.csv")
    for s in order_seg:
        key = s.split(",")[0].lower().replace(" ", "_").replace("-", "_")
        k[f"seg_{key}_customers"] = int(seg.loc[s, "customers"])
        k[f"seg_{key}_revenue"] = round(float(seg.loc[s, "revenue"]), 2)
    say("\n5. RFM segments (snapshot 2025-06-01)")
    say(seg[["customers", "customers_pct", "revenue", "revenue_pct", "avg_recency_days", "avg_orders",
             "avg_spend"]].to_string())

    # ---------------- 7. Revenue concentration
    spend = rfm.sort_values(["monetary", "customer_id"], ascending=[False, True])["monetary"].to_numpy()
    cum = spend.cumsum() / spend.sum()
    top20 = int(round(len(spend) * 0.2))
    k["top20pct_customers_revenue_pct"] = round(spend[:top20].sum() / spend.sum() * 100, 1)
    k["customers_for_80pct_revenue_pct"] = round((np.searchsorted(cum, 0.8) + 1) / len(spend) * 100, 1)
    pd.DataFrame({"customer_rank": np.arange(1, len(spend) + 1), "cumulative_revenue_share": cum.round(5)}) \
        .iloc[::50].to_csv(RESULTS / "pareto_curve.csv", index=False)
    say("\n6. Revenue concentration")
    say(f"Top 20% of customers bring {k['top20pct_customers_revenue_pct']}% of revenue; "
        f"{k['customers_for_80pct_revenue_pct']}% of customers bring 80%.")

    # ---------------- 8. Where customers are
    geo = orders.groupby("country").agg(revenue=("revenue", "sum"), customers=("customer_id", "nunique"))
    geo["revenue_pct"] = (geo["revenue"] / geo["revenue"].sum() * 100).round(1)
    geo = geo.sort_values("revenue", ascending=False).round(2)
    geo.to_csv(RESULTS / "revenue_by_country.csv")
    k["top_country"], k["top_country_revenue_pct"] = geo.index[0], float(geo["revenue_pct"].iloc[0])
    say("\n7. Revenue by country")
    say(geo.to_string())

    (RESULTS / "key_numbers.json").write_text(json.dumps(k, indent=2, default=str) + "\n", encoding="utf-8")
    (RESULTS / "analysis_summary.txt").write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
