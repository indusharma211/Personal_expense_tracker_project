# Demo video script (about 5 minutes)

1. **Problem (30 s).** Student with allowance + tuition + scholarship; show `README.md` summary. Say what goes wrong with simple totals: refunds, own-wallet transfers, uncategorised, month-end timestamps.
2. **Data (45 s).** Open `data/raw/raw_transactions.csv`; point at three date formats, `Rs. 450`, `-250`, blank modes. Run `python src/clean_data.py`; show `reports/data_quality_log.csv` and `671 = 638 + 33`.
3. **Tests (30 s).** `python tests/run_tests.py` -> 38 of 38 pass. Open `reports/test_results.csv`.
4. **Oracle (90 s).** Run `01_schema` ... `05_trigger`, then `EXEC pkg_budget_guard.check_all`. Show `07_verify.sql` monthly totals equal the answer key. Run `08_plsql_tests.sql` -> all PASS. Insert one expense that crosses 100 % and show the new `BUDGET_FLAG` row.
5. **Power BI (90 s).** Overview page: category donut, trend line, slicers. Heatmap page: breaches. Drill-through into Food Outside.
6. **Insights and limits (30 s).** Savings rate 7.8% and the scholarship effect; synthetic data; next steps.
