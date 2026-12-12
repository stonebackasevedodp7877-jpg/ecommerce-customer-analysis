"""Step 1: check and clean the raw AdventureWorks files, keep the online store only.

Reads   data/raw/*.csv  (tab-separated, no header row, column order from Microsoft's install script)
Writes  data/clean/orders.csv.gz        one row per online order
        data/clean/order_lines.csv.gz   one row per product line of those orders
        results/data_quality.txt     every check and every row removed, with the reason
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW, CLEAN, RESULTS = ROOT / "data" / "raw", ROOT / "data" / "clean", ROOT / "results"

# Analysis window: 36 full calendar months. The first month (2022-05) has only 2 days of orders,
# and the last month (2025-06) has no bike orders at all (see data_quality.txt), so both are left out.
WINDOW_START, WINDOW_END = "2022-06-01", "2025-05-31"

COLUMNS = {
    "SalesOrderHeader": "SalesOrderID RevisionNumber OrderDate DueDate ShipDate Status OnlineOrderFlag "
                        "SalesOrderNumber PurchaseOrderNumber AccountNumber CustomerID SalesPersonID TerritoryID "
                        "BillToAddressID ShipToAddressID ShipMethodID CreditCardID CreditCardApprovalCode "
                        "CurrencyRateID SubTotal TaxAmt Freight TotalDue Comment rowguid ModifiedDate",
    "SalesOrderDetail": "SalesOrderID SalesOrderDetailID CarrierTrackingNumber OrderQty ProductID SpecialOfferID "
                        "UnitPrice UnitPriceDiscount LineTotal rowguid ModifiedDate",
    "Customer": "CustomerID PersonID StoreID TerritoryID AccountNumber rowguid ModifiedDate",
    "SalesTerritory": "TerritoryID Name CountryRegionCode Group SalesYTD SalesLastYear CostYTD CostLastYear "
                      "rowguid ModifiedDate",
    "Product": "ProductID Name ProductNumber MakeFlag FinishedGoodsFlag Color SafetyStockLevel ReorderPoint "
               "StandardCost ListPrice Size SizeUnitMeasureCode WeightUnitMeasureCode Weight DaysToManufacture "
               "ProductLine Class Style ProductSubcategoryID ProductModelID SellStartDate SellEndDate "
               "DiscontinuedDate rowguid ModifiedDate",
    "ProductSubcategory": "ProductSubcategoryID ProductCategoryID Name rowguid ModifiedDate",
    "ProductCategory": "ProductCategoryID Name rowguid ModifiedDate",
}

log_lines: list[str] = []


def log(text: str = "") -> None:
    print(text)
    log_lines.append(text)


def check(name: str, bad_count: int) -> None:
    log(f"  [{'PASS' if bad_count == 0 else 'NOTE'}] {name}: {bad_count:,} problem rows")


def read(name: str) -> pd.DataFrame:
    df = pd.read_csv(RAW / f"{name}.csv", sep="\t", header=None, names=COLUMNS[name].split(),
                     dtype=str, keep_default_na=False, encoding="utf-8")
    log(f"  {name:20s} {len(df):>9,} rows")
    return df


def main() -> None:
    CLEAN.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    log("DATA QUALITY REPORT - AdventureWorks sample (fictional bike company), online store")
    log("=" * 78)
    log("1. Raw files read")
    h, d = read("SalesOrderHeader"), read("SalesOrderDetail")
    cust, terr = read("Customer"), read("SalesTerritory")
    prod, sub, cat = read("Product"), read("ProductSubcategory"), read("ProductCategory")

    # ---- types
    h["OrderDate"] = pd.to_datetime(h["OrderDate"])
    for c in ["SubTotal", "TaxAmt", "Freight", "TotalDue"]:
        h[c] = h[c].astype(float)
    for c in ["OrderQty"]:
        d[c] = d[c].astype(int)
    for c in ["UnitPrice", "UnitPriceDiscount", "LineTotal"]:
        d[c] = d[c].astype(float)

    log()
    log("2. Checks on the raw tables (whole company: online + reseller orders)")
    check("duplicate order IDs in the order table", h["SalesOrderID"].duplicated().sum())
    check("duplicate (order ID, line ID) in the line table",
          d.duplicated(["SalesOrderID", "SalesOrderDetailID"]).sum())
    check("order lines whose order is missing", (~d["SalesOrderID"].isin(h["SalesOrderID"])).sum())
    check("orders with no lines", (~h["SalesOrderID"].isin(d["SalesOrderID"])).sum())
    check("orders whose customer is not in the customer table", (~h["CustomerID"].isin(cust["CustomerID"])).sum())
    check("lines whose product is not in the product table", (~d["ProductID"].isin(prod["ProductID"])).sum())
    check("lines with quantity <= 0 or unit price <= 0", ((d["OrderQty"] <= 0) | (d["UnitPrice"] <= 0)).sum())
    line_calc = (d["OrderQty"] * d["UnitPrice"] * (1 - d["UnitPriceDiscount"])).round(2)
    check("lines where LineTotal != qty x price x (1 - discount)", ((line_calc - d["LineTotal"]).abs() > 0.01).sum())
    line_sum = d.groupby("SalesOrderID")["LineTotal"].sum()
    diff = (h.set_index("SalesOrderID")["SubTotal"] - line_sum).abs()
    check("orders where SubTotal != sum of their LineTotals", (diff > 0.01).sum())
    total_calc = (h["SubTotal"] + h["TaxAmt"] + h["Freight"]).round(2)
    check("orders where TotalDue != SubTotal + TaxAmt + Freight", ((total_calc - h["TotalDue"]).abs() > 0.01).sum())
    check("orders with a blank order date or customer", ((h["OrderDate"].isna()) | (h["CustomerID"] == "")).sum())
    log(f"  order dates run from {h['OrderDate'].min().date()} to {h['OrderDate'].max().date()}")
    log(f"  order status values: { {k: int(v) for k, v in h['Status'].value_counts().items()} }  (5 = shipped)")

    log()
    log("3. Keep the online store only (OnlineOrderFlag = 1)")
    online = h[h["OnlineOrderFlag"] == "1"].copy()
    log(f"  online orders {len(online):,} of {len(h):,} (the other {len(h) - len(online):,} are orders from "
        f"bike shops through sales reps)")
    online = online.merge(cust[["CustomerID", "StoreID"]], on="CustomerID", how="left")
    check("online orders placed by a store account instead of a person", (online["StoreID"] != "").sum())

    # product lookup with category names
    sub = sub.merge(cat[["ProductCategoryID", "Name"]].rename(columns={"Name": "category"}), on="ProductCategoryID")
    prod = prod.merge(sub[["ProductSubcategoryID", "Name", "category"]].rename(columns={"Name": "subcategory"}),
                      on="ProductSubcategoryID", how="left")
    lines = d[d["SalesOrderID"].isin(online["SalesOrderID"])].merge(
        prod[["ProductID", "Name", "subcategory", "category"]], on="ProductID", how="left")
    check("online lines with no product category", lines["category"].isna().sum())

    # Why the last month is left out: what was sold, month by month, at the edges of the data
    lines_m = lines.merge(online[["SalesOrderID", "OrderDate"]], on="SalesOrderID")
    lines_m["month"] = lines_m["OrderDate"].dt.to_period("M").astype(str)
    edge = lines_m[lines_m["month"].isin(["2022-05", "2025-04", "2025-05", "2025-06"])]
    pivot = edge.pivot_table(index="month", columns="category", values="LineTotal", aggfunc="sum", fill_value=0)
    log()
    log("4. Edge months (sales in US dollars by product category)")
    for line in pivot.round(0).to_string().splitlines():
        log("  " + line)
    first_days = online.loc[online["OrderDate"].dt.to_period("M") == "2022-05", "OrderDate"].dt.date.unique()
    log(f"  2022-05 has orders on only {len(first_days)} days ({', '.join(map(str, sorted(first_days)))}).")
    bikes_m = lines_m[(lines_m["category"] == "Bikes") & lines_m["month"].between("2022-06", "2025-05")]
    low = bikes_m.groupby("month")["LineTotal"].sum().min()
    log(f"  2025-06 has no bike sales at all, while every full month before it sold at least ${low:,.0f} of bikes,")
    log("  so the last month looks like an incomplete export, not a real collapse in sales.")

    log()
    log(f"5. Analysis window {WINDOW_START} to {WINDOW_END} (36 full months)")
    in_window = online["OrderDate"].between(WINDOW_START, WINDOW_END)
    removed = online[~in_window]
    log(f"  removed {len(removed):,} orders outside the window "
        f"(2022-05: {(removed['OrderDate'] < WINDOW_START).sum():,}, "
        f"2025-06: {(removed['OrderDate'] > WINDOW_END).sum():,})")
    online = online[in_window]
    lines = lines[lines["SalesOrderID"].isin(online["SalesOrderID"])]

    # ---- build clean tables
    terr_small = terr[["TerritoryID", "Name", "CountryRegionCode", "Group"]].rename(
        columns={"Name": "territory", "CountryRegionCode": "country", "Group": "region_group"})
    online = online.merge(terr_small, on="TerritoryID", how="left")
    flags = lines.assign(n=1).pivot_table(index="SalesOrderID", columns="category", values="n",
                                          aggfunc="sum", fill_value=0)
    orders = pd.DataFrame({
        "order_id": online["SalesOrderID"].astype(int),
        "order_date": online["OrderDate"].dt.date,
        "customer_id": online["CustomerID"].astype(int),
        "territory": online["territory"],
        "country": online["country"],
        "region_group": online["region_group"],
        "revenue": online["SubTotal"].round(2),
        "tax": online["TaxAmt"].round(2),
        "freight": online["Freight"].round(2),
    })
    n_lines = lines.groupby(lines["SalesOrderID"].astype(int)).size()
    orders["n_lines"] = orders["order_id"].map(n_lines)
    flags.index = flags.index.astype(int)
    for c in ["Bikes", "Accessories", "Clothing"]:
        col = flags[c] if c in flags else pd.Series(0, index=flags.index)
        orders[f"has_{c.lower()}"] = orders["order_id"].map(col).fillna(0).gt(0).astype(int)
    orders = orders.sort_values("order_id")

    order_lines = pd.DataFrame({
        "order_id": lines["SalesOrderID"].astype(int),
        "line_id": lines["SalesOrderDetailID"].astype(int),
        "product_id": lines["ProductID"].astype(int),
        "product_name": lines["Name"],
        "category": lines["category"],
        "subcategory": lines["subcategory"],
        "quantity": lines["OrderQty"],
        "unit_price": lines["UnitPrice"].round(4),
        "line_total": lines["LineTotal"].round(2),
    }).sort_values(["order_id", "line_id"])

    log()
    log("6. Clean tables written")
    log(f"  data/clean/orders.csv.gz       {len(orders):>7,} orders, {orders['customer_id'].nunique():,} customers, "
        f"revenue ${orders['revenue'].sum():,.2f}")
    log(f"  data/clean/order_lines.csv.gz  {len(order_lines):>7,} lines, line total ${order_lines['line_total'].sum():,.2f}")
    log("  Revenue = SubTotal (what the products sold for, before tax and shipping), in US dollars.")
    orders.to_csv(CLEAN / "orders.csv.gz", index=False)
    order_lines.to_csv(CLEAN / "order_lines.csv.gz", index=False)
    (RESULTS / "data_quality.txt").write_text("\n".join(log_lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
