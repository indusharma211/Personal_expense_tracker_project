-- =====================================================================
-- 06_queries.sql - business questions answered in Oracle SQL
-- =====================================================================
SET LINESIZE 200 PAGESIZE 100

-- Q1  Monthly income, expense, refunds and savings rate --------------------
SELECT year_month, income, gross_expense, refunds, net_expense, net_savings, savings_rate_pct
FROM   v_monthly_summary ORDER BY year_month;

-- Q2  Net spend by category for the year, with share of total --------------
SELECT c.category_name,
       SUM(f.net_spend)                                                   AS net_spend,
       ROUND(100 * RATIO_TO_REPORT(SUM(f.net_spend)) OVER (), 2)          AS share_pct
FROM   fact_txn f JOIN dim_category c ON c.category_id = f.category_id
WHERE  f.txn_type IN ('EXPENSE', 'REFUND')
GROUP  BY c.category_name ORDER BY net_spend DESC;

-- Q3  Months where spending beat income (negative savings) -------------------
SELECT year_month, income, net_expense, net_savings
FROM   v_monthly_summary WHERE net_savings < 0 ORDER BY net_savings;

-- Q4  Budget breaches and warnings, worst first -------------------------------
SELECT year_month, category_name, budget_amount, net_spend, utilisation_pct, status
FROM   v_budget_status WHERE status <> 'OK'
ORDER  BY CASE status WHEN 'BREACH' THEN 1 ELSE 2 END, utilisation_pct DESC;

-- Q5  Which categories breach most often? ----------------------------------------
SELECT category_name,
       COUNT(CASE WHEN status = 'BREACH'  THEN 1 END) AS breach_months,
       COUNT(CASE WHEN status = 'WARNING' THEN 1 END) AS warning_months,
       ROUND(AVG(utilisation_pct), 1)                 AS avg_utilisation_pct
FROM   v_budget_status GROUP BY category_name
ORDER  BY breach_months DESC, avg_utilisation_pct DESC;

-- Q6  Refunds that landed in a different month than the purchase ---------------------
SELECT refund_id, payee, category_name, purchase_ts, refund_ts, refund_amount
FROM   v_refund_detail WHERE crosses_month = 'Y' ORDER BY refund_ts;

-- Q7  Orphan refunds (purchase missing from the data) -----------------------------------
SELECT refund_id, refund_ts, refund_amount FROM v_refund_detail WHERE is_orphan_refund = 'Y';

-- Q8  Uncategorised expense: total, share of net spend, biggest merchants -------------------
SELECT payee, COUNT(*) AS payments, SUM(amount) AS total_amount
FROM   v_uncategorised GROUP BY payee ORDER BY total_amount DESC;

SELECT SUM(CASE WHEN c.category_name = 'Uncategorised' THEN f.net_spend ELSE 0 END)                AS uncategorised,
       SUM(f.net_spend)                                                                              AS all_net_spend,
       ROUND(100 * SUM(CASE WHEN c.category_name = 'Uncategorised' THEN f.net_spend ELSE 0 END)
             / SUM(f.net_spend), 2)                                                                   AS uncategorised_pct
FROM   fact_txn f JOIN dim_category c ON c.category_id = f.category_id
WHERE  f.txn_type IN ('EXPENSE', 'REFUND');

-- Q9  Month-end boundary check: rows in the last second of a month, and what a
--     BETWEEN filter would have lost ---------------------------------------------------------
SELECT txn_id, TO_CHAR(txn_ts, 'YYYY-MM-DD HH24:MI:SS') AS txn_ts, payee, amount
FROM   fact_txn
WHERE  txn_ts >= TRUNC(LAST_DAY(txn_ts)) + 23/24 + 59/1440      -- from 23:59:00 on the last day
  AND  txn_type = 'EXPENSE'
ORDER  BY txn_ts;

SELECT 'half-open (>= 1st AND < next 1st)' AS filter_used, COUNT(*) AS rows_in_june
FROM   fact_txn WHERE txn_ts >= DATE '2026-06-01' AND txn_ts < DATE '2026-07-01'
UNION ALL
SELECT 'BETWEEN 1st AND last day (drops 00:00:01-23:59:59 of the last day)', COUNT(*)
FROM   fact_txn WHERE txn_ts BETWEEN DATE '2026-06-01' AND DATE '2026-06-30';

-- Q10 Rent paid early: a month with two rent payments and a month with none --------------------
SELECT TO_CHAR(TRUNC(f.txn_ts, 'MM'), 'YYYY-MM') AS year_month, COUNT(*) AS rent_payments, SUM(f.amount) AS rent_paid
FROM   fact_txn f JOIN dim_category c ON c.category_id = f.category_id
WHERE  c.category_name = 'Room Rent' AND f.txn_type = 'EXPENSE'
GROUP  BY TRUNC(f.txn_ts, 'MM') ORDER BY 1;

-- Q11 Wallet balances at year-end ---------------------------------------------------------------
SELECT wallet_name, opening_balance, net_movement, closing_balance FROM v_wallet_balance ORDER BY wallet_id;

-- Q12 Weekday vs weekend: average daily spend ------------------------------------------------------
SELECT is_weekend, COUNT(*) AS days, ROUND(AVG(gross_expense), 2) AS avg_daily_spend
FROM   v_daily_spend GROUP BY is_weekend;

-- Q13 Share of expense value by payment mode ---------------------------------------------------------
SELECT m.mode_name, SUM(f.amount) AS spend,
       ROUND(100 * RATIO_TO_REPORT(SUM(f.amount)) OVER (), 2) AS share_pct
FROM   fact_txn f JOIN dim_pay_mode m ON m.mode_id = f.mode_id
WHERE  f.txn_type = 'EXPENSE' GROUP BY m.mode_name ORDER BY spend DESC;

-- Q14 Income mix: how much of the year income did the student earn on their own? ----------------------------------------
SELECT c.category_name, SUM(f.amount) AS income,
       ROUND(100 * RATIO_TO_REPORT(SUM(f.amount)) OVER (), 2) AS share_pct
FROM   fact_txn f JOIN dim_category c ON c.category_id = f.category_id
WHERE  f.txn_type = 'INCOME' GROUP BY c.category_name ORDER BY income DESC;

-- Q15 Running (cumulative) savings through the year -----------------------------------------------------------
SELECT year_month, net_savings,
       SUM(net_savings) OVER (ORDER BY year_month) AS cumulative_savings
FROM   v_monthly_summary ORDER BY year_month;

-- Q16 Month-on-month change in net expense -----------------------------------------------------------------------
SELECT year_month, net_expense,
       net_expense - LAG(net_expense) OVER (ORDER BY year_month) AS change_vs_prev_month
FROM   v_monthly_summary ORDER BY year_month;

-- Q17 Transfers must balance: every transfer_ref has an OUT and an IN of equal value ---------------------------------
SELECT transfer_ref,
       SUM(CASE WHEN txn_type = 'TRANSFER_OUT' THEN amount END) AS out_amount,
       SUM(CASE WHEN txn_type = 'TRANSFER_IN'  THEN amount END) AS in_amount
FROM   fact_txn WHERE transfer_ref IS NOT NULL
GROUP  BY transfer_ref
HAVING NVL(SUM(CASE WHEN txn_type = 'TRANSFER_OUT' THEN amount END), -1)
    <> NVL(SUM(CASE WHEN txn_type = 'TRANSFER_IN'  THEN amount END), -2);   -- expect 0 rows

-- Q18 Alerts written by PL/SQL ---------------------------------------------------------------------------------------------
SELECT flag_level, COUNT(*) AS months FROM budget_flag GROUP BY flag_level;
SELECT flag_message FROM budget_flag WHERE flag_level = 'BREACH' ORDER BY utilisation_pct DESC FETCH FIRST 10 ROWS ONLY;
