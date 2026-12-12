"""Step 4: check every headline number a second way.

Loads data/clean/*.csv into SQLite, runs sql/03_key_numbers.sql and sql/04_monthly_trend.sql,
and compares each SQL result with the pandas result (results/key_numbers.json, results/monthly_trend.csv).
Writes results/cross_check.txt with PASS / FAIL for every number. Exits with an error if anything fails.
"""
from pathlib import Path
import json
import sqlite3
import sys
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CLEAN, RESULTS, SQL = ROOT / "data" / "clean", ROOT / "results", ROOT / "sql"
DB = ROOT / "data" / "sales.db"


def statements(path: Path) -> list[str]:
    text = "\n".join(line for line in path.read_text().splitlines() if not line.strip().startswith("--"))
    return [s.strip() for s in text.split(";") if s.strip()]


def same(a, b) -> bool:
    if isinstance(a, str) or isinstance(b, str):
        return str(a) == str(b)
    return abs(float(a) - float(b)) <= 0.011          # money is rounded to cents in both


def main() -> None:
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.executescript((SQL / "01_schema.sql").read_text())
    orders = pd.read_csv(CLEAN / "orders.csv.gz")
    lines = pd.read_csv(CLEAN / "order_lines.csv.gz")
    orders.to_sql("orders", con, if_exists="append", index=False)
    lines.to_sql("order_lines", con, if_exists="append", index=False)
    con.executescript((SQL / "02_customer_views.sql").read_text())

    sql_values: dict = {}
    for stmt in statements(SQL / "03_key_numbers.sql"):
        for metric, value in con.execute(stmt).fetchall():
            sql_values[metric] = value
    py_values = json.loads((RESULTS / "key_numbers.json").read_text())

    out, fails = [], 0
    out.append("CROSS-CHECK: pandas (python/analysis.py) vs SQL (sql/03_key_numbers.sql, sql/04_monthly_trend.sql)")
    out.append("=" * 96)
    out.append(f"{'metric':42s} {'pandas':>18s} {'SQL':>18s}  result")
    for metric, py in py_values.items():
        sq = sql_values.get(metric, "missing")
        ok = sq != "missing" and same(py, sq)
        fails += not ok
        out.append(f"{metric:42s} {str(py):>18s} {str(sq):>18s}  {'PASS' if ok else 'FAIL'}")
    extra = sorted(set(sql_values) - set(py_values))
    if extra:
        out.append(f"SQL-only metrics with no pandas twin: {extra}  FAIL")
        fails += 1

    # month-by-month table, every cell
    sql_month = pd.read_sql_query((SQL / "04_monthly_trend.sql").read_text(), con)
    py_month = pd.read_csv(RESULTS / "monthly_trend.csv")
    cells = bad = 0
    for col in [c for c in sql_month.columns if c != "month"]:
        for a, b in zip(py_month[col], sql_month[col]):
            cells += 1
            bad += not same(a, b)
    rows_ok = list(py_month["month"]) == list(sql_month["month"])
    fails += bad + (not rows_ok)
    out.append(f"{'monthly_trend: ' + str(len(sql_month)) + ' months x ' + str(len(sql_month.columns) - 1) + ' columns':42s}"
               f" {cells - bad:>12,} of {cells:,} cells match  {'PASS' if bad == 0 and rows_ok else 'FAIL'}")

    # each customer's segment, one by one
    py_rfm = pd.read_csv(RESULTS / "rfm_customers.csv").set_index("customer_id").sort_index()
    sql_rfm = pd.read_sql_query("SELECT * FROM v_customer_rfm", con).set_index("customer_id").sort_index()
    diff = {c: int((py_rfm[c] != sql_rfm[c]).sum()) for c in ["recency_days", "frequency", "r_score",
                                                               "f_score", "m_score", "segment"]}
    rfm_ok = sum(diff.values()) == 0 and len(py_rfm) == len(sql_rfm)
    fails += not rfm_ok
    out.append(f"{'rfm_customers: ' + format(len(sql_rfm), ',') + ' customers, scores + segment':42s}"
               f" {'differences: ' + str(sum(diff.values())):>37s}  {'PASS' if rfm_ok else 'FAIL'}")

    out.append("=" * 96)
    out.append(f"{len(py_values) + 2} checks, {fails} failed" if fails else
               f"All {len(py_values) + 2} checks PASS: every number matches when computed twice.")
    text = "\n".join(out) + "\n"
    print(text)
    (RESULTS / "cross_check.txt").write_text(text, encoding="utf-8")
    con.close()
    if fails:
        sys.exit(1)


if __name__ == "__main__":
    main()
