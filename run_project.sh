#!/usr/bin/env bash
# =============================================================================
# Online store customer analysis - one-command runner
#   STEP 1  download Microsoft's AdventureWorks sample CSVs      -> data/raw/
#   STEP 2  check and clean, keep the online store, 36 months    -> data/clean/, results/data_quality.txt
#   STEP 3  the analysis in pandas                               -> results/*.csv, key_numbers.json
#   STEP 4  the charts                                           -> charts/*.png
#   STEP 5  every number again in SQL (SQLite) and compare       -> results/cross_check.txt
# Needs: Python 3.10+ with pandas, numpy, matplotlib  (pip install -r requirements.txt)
# SQLite comes with Python, so no database server is needed.
# =============================================================================
set -euo pipefail
cd "$(dirname "$0")"
step() { printf '\n========== %s ==========\n' "$1"; }

step "STEP 1  Download"
if [ -f data/raw/SalesOrderHeader.csv ]; then echo "data/raw already there; skipping (delete it to download again)."
else python3 python/download_data.py; fi

step "STEP 2  Clean";        python3 python/clean_data.py
step "STEP 3  Analysis";     python3 python/analysis.py
step "STEP 4  Charts";       python3 python/make_charts.py
step "STEP 5  Cross-check";  python3 python/cross_check.py
echo; echo "Done. Start with results/analysis_summary.txt and results/cross_check.txt."
