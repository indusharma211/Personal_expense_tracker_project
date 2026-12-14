-- =====================================================================
-- Analytical views. All month logic groups on TRUNC(txn_ts,'MM'), so a
-- payment at 23:59:59 on the last day stays in its own month.
-- (A BETWEEN month_start AND month_end filter would silently lose it.)
-- =====================================================================

-- 1. Monthly income / expense / savings --------------------------------------
CREATE OR REPLACE VIEW v_monthly_summary AS
SELECT TRUNC(f.txn_ts, 'MM')                                             AS month_start,
       TO_CHAR(f.txn_ts, 'YYYY-MM')                                      AS year_month,
       SUM(CASE WHEN f.txn_type = 'INCOME'  THEN f.amount ELSE 0 END)    AS income,
       SUM(CASE WHEN f.txn_type = 'EXPENSE' THEN f.amount ELSE 0 END)    AS gross_expense,
       SUM(CASE WHEN f.txn_type = 'REFUND'  THEN f.amount ELSE 0 END)    AS refunds,
       SUM(f.net_spend)                                                  AS net_expense,
       SUM(CASE WHEN f.txn_type = 'INCOME' THEN f.amount ELSE 0 END) - SUM(f.net_spend) AS net_savings,
       ROUND(100 * (SUM(CASE WHEN f.txn_type = 'INCOME' THEN f.amount ELSE 0 END) - SUM(f.net_spend))
             / NULLIF(SUM(CASE WHEN f.txn_type = 'INCOME' THEN f.amount ELSE 0 END), 0), 2) AS savings_rate_pct
FROM   fact_txn f
GROUP  BY TRUNC(f.txn_ts, 'MM'), TO_CHAR(f.txn_ts, 'YYYY-MM');

-- 2. Net spend per category per month (refunds subtracted in the month received) -
CREATE OR REPLACE VIEW v_category_month_net AS
SELECT TRUNC(f.txn_ts, 'MM') AS month_start,
       c.category_id,
       c.category_name,
       SUM(f.net_spend)      AS net_spend
FROM   fact_txn f
JOIN   dim_category c ON c.category_id = f.category_id
WHERE  f.txn_type IN ('EXPENSE', 'REFUND')
GROUP  BY TRUNC(f.txn_ts, 'MM'), c.category_id, c.category_name;

-- 3. Budget status: same rule as PKG_BUDGET_GUARD (kept in sync, then cross-checked) -
--    BREACH  : net spend  > budget
--    WARNING : net spend >= 75 % of budget (exactly 100 % is a WARNING)
--    OK      : below 75 %
CREATE OR REPLACE VIEW v_budget_status AS
SELECT b.budget_id,
       b.budget_month,
       TO_CHAR(b.budget_month, 'YYYY-MM') AS year_month,
       c.category_id,
       c.category_name,
       b.budget_amount,
       NVL(n.net_spend, 0)                AS net_spend,
       ROUND(100 * NVL(n.net_spend, 0) / b.budget_amount, 2) AS utilisation_pct,
       CASE WHEN NVL(n.net_spend, 0) > b.budget_amount            THEN 'BREACH'
            WHEN NVL(n.net_spend, 0) * 100 >= 75 * b.budget_amount THEN 'WARNING'
            ELSE 'OK' END                 AS status
FROM   monthly_budget b
JOIN   dim_category c ON c.category_id = b.category_id
LEFT   JOIN v_category_month_net n
       ON n.category_id = b.category_id AND n.month_start = b.budget_month;

-- 4. Current balance of every wallet --------------------------------------------
CREATE OR REPLACE VIEW v_wallet_balance AS
SELECT w.wallet_id, w.wallet_name, w.opening_balance,
       NVL(SUM(f.balance_effect), 0)                      AS net_movement,
       w.opening_balance + NVL(SUM(f.balance_effect), 0)  AS closing_balance
FROM   dim_wallet w
LEFT   JOIN fact_txn f ON f.wallet_id = w.wallet_id
GROUP  BY w.wallet_id, w.wallet_name, w.opening_balance;

-- 5. Uncategorised spend stays visible ---------------------------------------------
CREATE OR REPLACE VIEW v_uncategorised AS
SELECT f.txn_id, f.txn_ts, f.payee, f.amount, m.mode_name
FROM   fact_txn f
JOIN   dim_category c ON c.category_id = f.category_id
JOIN   dim_pay_mode m ON m.mode_id = f.mode_id
WHERE  c.category_name = 'Uncategorised' AND f.txn_type = 'EXPENSE';

-- 6. Refunds next to the purchase they reverse -----------------------------------------
CREATE OR REPLACE VIEW v_refund_detail AS
SELECT r.txn_id AS refund_id, r.txn_ts AS refund_ts, r.amount AS refund_amount,
       p.txn_id AS purchase_id, p.txn_ts AS purchase_ts, p.amount AS purchase_amount,
       p.payee, c.category_name,
       CASE WHEN TRUNC(r.txn_ts, 'MM') <> TRUNC(p.txn_ts, 'MM') THEN 'Y' ELSE 'N' END AS crosses_month,
       r.is_orphan_refund
FROM   fact_txn r
LEFT   JOIN fact_txn p ON p.txn_id = r.ref_txn_id
JOIN   dim_category c ON c.category_id = r.category_id
WHERE  r.txn_type = 'REFUND';

-- 7. Daily spend (used for weekday / weekend patterns) ------------------------------------
CREATE OR REPLACE VIEW v_daily_spend AS
SELECT d.cal_date, d.day_name, d.day_of_week, d.is_weekend, d.year_month,
       NVL(SUM(CASE WHEN f.txn_type = 'EXPENSE' THEN f.amount END), 0) AS gross_expense
FROM   dim_calendar d
LEFT   JOIN fact_txn f ON f.date_key = d.date_key
GROUP  BY d.cal_date, d.day_name, d.day_of_week, d.is_weekend, d.year_month;
