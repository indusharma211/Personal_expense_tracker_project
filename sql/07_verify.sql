-- =====================================================================
-- 07_verify.sql - print Oracle's own totals so they can be compared with the
-- source control totals in  data/answer_key/monthly_totals.csv  and
-- reports/monthly_summary.csv  (expected values are in the comments).
-- =====================================================================
SET LINESIZE 200 PAGESIZE 100

PROMPT === 1. monthly totals (must match data/answer_key/monthly_totals.csv to the paisa) ===
SELECT year_month, income, gross_expense, refunds, net_expense, net_savings
FROM   v_monthly_summary ORDER BY year_month;

PROMPT === 2. year totals ===
SELECT SUM(income) AS total_income, SUM(gross_expense) AS gross_expense,
       SUM(refunds) AS refunds, SUM(net_expense) AS net_expense, SUM(net_savings) AS net_savings
FROM   v_monthly_summary;

PROMPT === 3. category-month net spend must equal data/answer_key/category_month_net.csv ===
SELECT COUNT(*) AS category_month_rows FROM v_category_month_net;

PROMPT === 4. wallet closing balances (must match data/answer_key/closing_balances.csv) ===
SELECT wallet_name, closing_balance FROM v_wallet_balance ORDER BY wallet_id;

PROMPT === 5. integrity: every fact row has all its dimension rows (expect 0 for each) ===
SELECT (SELECT COUNT(*) FROM fact_txn f LEFT JOIN dim_calendar d ON d.date_key = f.date_key WHERE d.date_key IS NULL) AS missing_date,
       (SELECT COUNT(*) FROM fact_txn f LEFT JOIN dim_wallet   w ON w.wallet_id = f.wallet_id WHERE w.wallet_id IS NULL) AS missing_wallet,
       (SELECT COUNT(*) FROM fact_txn f LEFT JOIN dim_category c ON c.category_id = f.category_id WHERE c.category_id IS NULL) AS missing_category,
       (SELECT COUNT(*) FROM fact_txn f LEFT JOIN dim_pay_mode m ON m.mode_id = f.mode_id WHERE m.mode_id IS NULL) AS missing_mode,
       (SELECT COUNT(*) FROM fact_txn WHERE TRUNC(txn_ts) <> TO_DATE(date_key, 'YYYYMMDD')) AS date_key_mismatch
FROM dual;

PROMPT === 6. budget status after  EXEC pkg_budget_guard.check_all  (compare with reports/budget_status_expected.csv) ===
SELECT status, COUNT(*) AS category_months FROM v_budget_status GROUP BY status ORDER BY 1;
SELECT flag_level, COUNT(*) AS flagged_months FROM budget_flag GROUP BY flag_level ORDER BY 1;

PROMPT === 7. PL/SQL flags must equal the SQL view (expect 0 rows) ===
SELECT s.year_month, s.category_name, s.status AS view_status, f.flag_level AS plsql_flag
FROM   v_budget_status s LEFT JOIN budget_flag f ON f.budget_id = s.budget_id
WHERE  (s.status = 'OK' AND f.budget_id IS NOT NULL)
   OR  (s.status <> 'OK' AND (f.budget_id IS NULL OR f.flag_level <> s.status OR f.net_spend <> s.net_spend));
