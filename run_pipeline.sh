#!/usr/bin/env bash
# Runs the whole project end to end (a few seconds). Stops at the first error.
set -euo pipefail
cd "$(dirname "$0")/src"
python3 generate_data.py          # raw dirty CSVs + answer key
python3 clean_data.py             # cleaning rules, rejects, quality log
python3 analysis.py               # KPIs, charts, Power BI tables, expected budget status
python3 build_sql_load.py         # sql/02_load_data.sql and sql/08_plsql_tests.sql
python3 make_diagrams.py          # architecture + ER diagram
cd ..
python3 tests/run_tests.py        # 38 checks -> reports/test_results.csv
cd src
python3 build_report.py           # PDF report
python3 build_docs.py             # README, docs, Power BI guide
