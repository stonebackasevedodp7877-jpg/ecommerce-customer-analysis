"""Download the AdventureWorks sample CSV files that this project uses.

Source: Microsoft SQL Server Samples, AdventureWorks OLTP install script
https://github.com/microsoft/sql-server-samples/tree/master/samples/databases/adventure-works/oltp-install-script
License: MIT (Copyright (c) Microsoft Corporation). The license text is saved next to the data.
AdventureWorks is a FICTIONAL bike company; the data is Microsoft's sample data, not a real store.
"""
from pathlib import Path
import urllib.request

BASE = ("https://raw.githubusercontent.com/microsoft/sql-server-samples/master/"
        "samples/databases/adventure-works/oltp-install-script/")
LICENSE_URL = "https://raw.githubusercontent.com/microsoft/sql-server-samples/master/license.txt"
FILES = ["SalesOrderHeader", "SalesOrderDetail", "Customer", "SalesTerritory",
         "Product", "ProductSubcategory", "ProductCategory"]

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"


def fetch(url: str, dest: Path) -> None:
    with urllib.request.urlopen(url, timeout=120) as resp:
        dest.write_bytes(resp.read())
    print(f"saved {dest.name:28s} {dest.stat().st_size:>12,} bytes")


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        fetch(BASE + name + ".csv", RAW / f"{name}.csv")
    fetch(LICENSE_URL, RAW / "MICROSOFT_SAMPLES_LICENSE.txt")


if __name__ == "__main__":
    main()
