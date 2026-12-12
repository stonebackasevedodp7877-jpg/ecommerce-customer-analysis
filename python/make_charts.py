"""Step 3: draw the charts used in the README (matplotlib, PNG).

Reads results/*.csv written by analysis.py. Writes charts/*.png.
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RESULTS, CHARTS = ROOT / "results", ROOT / "charts"

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
SEQ = ["#ffffff", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
LAUNCH = "2024-05"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": TEXT, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": GRID, "axes.titleweight": "bold",
    "axes.titlesize": 12, "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "figure.dpi": 150, "savefig.bbox": "tight",
    "savefig.facecolor": "white", "axes.axisbelow": True,
})


def money(x, _=None):
    return f"${x / 1e6:.1f}M" if abs(x) >= 1e6 else f"${x / 1e3:.0f}K"


def mark_launch(ax, months, y_text):
    i = months.index(LAUNCH)
    ax.axvline(i, color=MUTED, lw=1, ls="--", zorder=0)
    ax.text(i - 0.4, y_text, "May 2024: accessories\nand clothing go on sale", ha="right", va="top",
            fontsize=8.5, color=MUTED)


def monthly_trend():
    m = pd.read_csv(RESULTS / "monthly_trend.csv")
    months = list(m["month"])
    x = np.arange(len(months))
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6.2), sharex=True, gridspec_kw={"hspace": 0.35})
    a1.plot(x, m["revenue"], color=BLUE, lw=2)
    a1.yaxis.set_major_formatter(mtick.FuncFormatter(money))
    a1.set_ylim(0, m["revenue"].max() * 1.15)
    a1.set_title("Monthly revenue (products only, before tax and shipping)")
    mark_launch(a1, months, m["revenue"].max() * 1.12)
    peak = m["revenue"].idxmax()
    a1.annotate(f"{months[peak]}: {money(m['revenue'][peak])}", (peak, m["revenue"][peak]),
                xytext=(-8, 6), textcoords="offset points", ha="right", fontsize=8.5)
    a2.plot(x, m["orders"], color=BLUE, lw=2)
    a2.set_ylim(0, m["orders"].max() * 1.15)
    a2.yaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))
    a2.set_title("Monthly orders")
    mark_launch(a2, months, m["orders"].max() * 1.12)
    a2.set_xticks(x[::3], [s for s in months[::3]], rotation=0, fontsize=8.5)
    for a in (a1, a2):
        a.grid(axis="x", visible=False)
        a.set_xlim(-0.5, len(months) - 0.5)
    fig.savefig(CHARTS / "01_monthly_trend.png")
    plt.close(fig)


def new_vs_returning():
    m = pd.read_csv(RESULTS / "monthly_trend.csv")
    months = list(m["month"])
    x = np.arange(len(months))
    fig, ax = plt.subplots(figsize=(10, 4.2))
    ax.bar(x, m["new_customers"], width=0.8, color=BLUE, label="New customers (first order)",
           edgecolor="white", linewidth=1)
    ax.bar(x, m["returning_customers"], width=0.8, bottom=m["new_customers"], color=ORANGE,
           label="Returning customers", edgecolor="white", linewidth=1)
    ax.set_title("Customers who ordered each month: new vs returning")
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))
    ax.set_xticks(x[::3], months[::3], fontsize=8.5)
    ax.grid(axis="x", visible=False)
    ax.set_xlim(-0.6, len(months) - 0.4)
    top = (m["new_customers"] + m["returning_customers"]).max()
    ax.set_ylim(0, top * 1.18)
    mark_launch(ax, months, top * 1.15)
    ax.legend(loc="upper left", frameon=False)
    fig.savefig(CHARTS / "02_new_vs_returning.png")
    plt.close(fig)


def cohort_heatmap():
    r = pd.read_csv(RESULTS / "cohort_retention.csv", index_col=0)
    r = r.drop(columns="0")              # month 0 is always 100%
    data = r.to_numpy(dtype=float) * 100
    cmap = LinearSegmentedColormap.from_list("blue", SEQ)
    cmap.set_bad("#f4f4f4")
    fig, ax = plt.subplots(figsize=(10, 7.5))
    im = ax.imshow(np.ma.masked_invalid(data), aspect="auto", cmap=cmap, vmin=0, vmax=np.nanmax(data))
    ax.set_title("Cohort retention: % of each month's new customers who order again N months later")
    ax.set_yticks(range(0, len(r.index), 3), r.index[::3], fontsize=8)
    ax.set_xticks(range(0, data.shape[1], 3), [str(int(c)) for c in r.columns[::3]], fontsize=8)
    ax.set_xlabel("Months after the first order")
    ax.set_ylabel("Month of first order (cohort)")
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cb.ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    cb.outline.set_visible(False)
    launch_row = list(r.index).index(LAUNCH)
    ax.axhline(launch_row - 0.5, color=ORANGE, lw=1.5)
    ax.text(data.shape[1] - 0.5, launch_row - 0.8, "cohorts from May 2024 (accessories on sale)",
            ha="right", va="bottom", fontsize=8.5, color=TEXT)
    ax.text(0.5, 0.5, "Customers from before May 2024 almost never\nreturned until accessories went on sale;\n"
            "then many came back at once (the diagonal band).", fontsize=8.5, color=TEXT, va="top")
    fig.savefig(CHARTS / "03_cohort_retention.png")
    plt.close(fig)


def rfm_segments():
    s = pd.read_csv(RESULTS / "rfm_segments.csv", index_col=0)
    labels = list(s.index)
    y = np.arange(len(labels))
    h = 0.36
    fig, ax = plt.subplots(figsize=(9, 4.6))
    b1 = ax.barh(y - h / 2 - 0.01, s["customers_pct"], height=h, color=BLUE, label="% of customers")
    b2 = ax.barh(y + h / 2 + 0.01, s["revenue_pct"], height=h, color=ORANGE, label="% of revenue")
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_width() + 0.6, b.get_y() + b.get_height() / 2, f"{b.get_width():.1f}%",
                    va="center", fontsize=8.5, color=TEXT)
    ax.set_yticks(y, [f"{l}\n({int(c):,} customers)" for l, c in zip(labels, s["customers"])], fontsize=9)
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.set_xlim(0, max(s["customers_pct"].max(), s["revenue_pct"].max()) * 1.15)
    ax.grid(axis="y", visible=False)
    ax.set_title("RFM segments: share of customers vs share of revenue")
    ax.legend(loc="lower right", frameon=False)
    fig.savefig(CHARTS / "04_rfm_segments.png")
    plt.close(fig)


def pareto():
    p = pd.read_csv(RESULTS / "pareto_curve.csv")
    n = p["customer_rank"].max()
    xs = p["customer_rank"] / n * 100
    ys = p["cumulative_revenue_share"] * 100
    fig, ax = plt.subplots(figsize=(7, 4.6))
    ax.plot(xs, ys, color=BLUE, lw=2)
    import json
    k = json.loads((RESULTS / "key_numbers.json").read_text())
    y20, x80 = k["top20pct_customers_revenue_pct"], k["customers_for_80pct_revenue_pct"]
    ax.plot([20], [y20], "o", color=BLUE, ms=8, mec="white", mew=2)
    ax.plot([x80], [80], "o", color=BLUE, ms=8, mec="white", mew=2)
    ax.annotate(f"top 20% of customers\n= {y20:.0f}% of revenue", (20, y20), xytext=(12, -30),
                textcoords="offset points", fontsize=9)
    ax.annotate(f"{x80:.0f}% of customers\n= 80% of revenue", (x80, 80), xytext=(12, -32),
                textcoords="offset points", fontsize=9)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 102)
    ax.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.set_xlabel("Customers, biggest spenders first")
    ax.set_ylabel("Share of total revenue")
    ax.set_title("Revenue concentration (Pareto curve)")
    fig.savefig(CHARTS / "05_pareto.png")
    plt.close(fig)


def repeat_rates():
    a = pd.read_csv(RESULTS / "repeat_within_180_days.csv", index_col=0)
    b = pd.read_csv(RESULTS / "repeat_by_first_order_type.csv", index_col=0)
    rows = [("First order before May 2024", a.loc["first order before May 2024", "rate_pct"],
             a.loc["first order before May 2024", "customers"]),
            ("First order May 2024+, with a bike", b.loc["first order had a bike", "rate_pct"],
             b.loc["first order had a bike", "customers"]),
            ("First order May 2024+, no bike", b.loc["first order had no bike", "rate_pct"],
             b.loc["first order had no bike", "customers"])]
    fig, ax = plt.subplots(figsize=(8, 3.2))
    y = np.arange(len(rows))
    bars = ax.barh(y, [r[1] for r in rows], height=0.55, color=BLUE)
    for bar, r in zip(bars, rows):
        ax.text(bar.get_width() + 0.4, bar.get_y() + bar.get_height() / 2, f"{r[1]:.1f}%",
                va="center", fontsize=9)
    ax.set_yticks(y, [f"{r[0]}\n({int(r[2]):,} customers)" for r in rows], fontsize=9)
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.set_xlim(0, max(r[1] for r in rows) * 1.2)
    ax.grid(axis="y", visible=False)
    ax.set_title("Came back for a 2nd order within 180 days")
    fig.savefig(CHARTS / "06_repeat_within_180_days.png")
    plt.close(fig)


def main():
    CHARTS.mkdir(exist_ok=True)
    monthly_trend()
    new_vs_returning()
    cohort_heatmap()
    rfm_segments()
    pareto()
    repeat_rates()
    print("charts saved:", ", ".join(sorted(p.name for p in CHARTS.glob("*.png"))))


if __name__ == "__main__":
    main()
