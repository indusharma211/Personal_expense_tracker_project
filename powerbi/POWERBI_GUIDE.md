# Power BI build guide (about 30-40 minutes)

Power BI Desktop runs on Windows. Save the finished report as `powerbi/CampusPurse_Dashboard.pbix`.

## 1. Load the data
*Home > Get data > Text/CSV*, load every file in `powerbi/data/`:
`fact_txn`, `dim_calendar`, `dim_category`, `dim_wallet`, `dim_pay_mode`, `budget_status`, `monthly_summary` (optional).
Set types: `fact_txn[txn_ts]` Date/Time, `dim_calendar[cal_date]` Date, `budget_status[budget_month]` Date, amounts Decimal number.
Then *View > Themes > Browse for themes* and pick `powerbi/CampusPurse_theme.json`.
(If your Oracle database is loaded you may instead connect with *Get data > Oracle database* to the tables created by `sql/01_schema.sql`.)

## 2. Model (6 relationships, all many-to-one, single direction)
| From (many) | To (one) |
|---|---|
| fact_txn[date_key] | dim_calendar[date_key] |
| fact_txn[wallet_id] | dim_wallet[wallet_id] |
| fact_txn[category_id] | dim_category[category_id] |
| fact_txn[mode_id] | dim_pay_mode[mode_id] |
| budget_status[category_id] | dim_category[category_id] |
| budget_status[budget_date_key] | dim_calendar[date_key] |

Mark `dim_calendar` as the date table (column `cal_date`). Create the hierarchy Academic term > Quarter > Month (`year_month`) > Day.
Sort `month_name` by `month_no`.

## 3. DAX measures (23)
```DAX
Income = CALCULATE(SUM(fact_txn[amount]), fact_txn[txn_type] = "INCOME")
Gross Expense = CALCULATE(SUM(fact_txn[amount]), fact_txn[txn_type] = "EXPENSE")
Refunds = CALCULATE(SUM(fact_txn[amount]), fact_txn[txn_type] = "REFUND")
Net Expense = [Gross Expense] - [Refunds]
Net Savings = [Income] - [Net Expense]
Savings Rate = DIVIDE([Net Savings], [Income])
Txn Count = COUNTROWS(fact_txn)
Avg Daily Spend = DIVIDE([Gross Expense], DISTINCTCOUNT(dim_calendar[cal_date]))
Net Expense MoM Change = [Net Expense] - CALCULATE([Net Expense], DATEADD(dim_calendar[cal_date], -1, MONTH))
Budget Amount = SUM(budget_status[budget_amount])
Budgeted Net Spend = CALCULATE([Net Expense], dim_category[is_budgeted] = "Y")
Utilisation % = DIVIDE([Budgeted Net Spend], [Budget Amount])
Breach Count = CALCULATE(COUNTROWS(budget_status), budget_status[status] = "BREACH")
Warning Count = CALCULATE(COUNTROWS(budget_status), budget_status[status] = "WARNING")
Breach Rate = DIVIDE([Breach Count], COUNTROWS(budget_status))
Over Budget Amount = SUMX(budget_status, MAX(0, budget_status[net_spend] - budget_status[budget_amount]))
Refund Rate = DIVIDE([Refunds], [Gross Expense])
Uncategorised Spend = CALCULATE([Net Expense], dim_category[category_name] = "Uncategorised")
Uncategorised Share = DIVIDE([Uncategorised Spend], [Net Expense])
Allowance = CALCULATE(SUM(fact_txn[amount]), fact_txn[txn_type] = "INCOME", dim_category[category_name] = "Allowance")
Allowance Coverage = DIVIDE([Allowance], [Net Expense])
Self-earned Share = DIVIDE([Income] - [Allowance], [Income])
Closing Balance =
    SUM(dim_wallet[opening_balance]) +
    CALCULATE(SUM(fact_txn[balance_effect]),
              FILTER(ALL(dim_calendar), dim_calendar[cal_date] <= MAX(dim_calendar[cal_date])))
```
Colour helper for the heatmap: 
```DAX
Status Colour = SWITCH(TRUE(), [Utilisation %] > 1, "#FF6B5B", [Utilisation %] >= 0.75, "#FFB547", "#2BB3A3")
```

## 4. Pages
**Page 1 Overview**
- Cards: Income, Net Expense, Net Savings, Savings Rate, Breach Count.
- **Category pie (donut):** Legend `dim_category[category_name]`, Values `[Net Expense]`; filter `dim_category[category_group]` = EXPENSE.
- **Trend line:** X `dim_calendar[year_month]`, Y `[Income]` and `[Net Expense]`.
- Slicers: `dim_calendar[year_month]`, `dim_category[category_name]`, `dim_wallet[wallet_name]`, `dim_pay_mode[mode_name]` (Sync slicers to pages 1-3).

**Page 2 Spending breakdown**
- Matrix with drill-down: Rows `dim_category[category_name]` > `fact_txn[payee]`, Values `[Net Expense]`, `[Txn Count]`.
- Bar charts: `[Gross Expense]` by `dim_pay_mode[mode_name]`, by `dim_wallet[wallet_name]`, `[Avg Daily Spend]` by `dim_calendar[day_name]`.
- Top 10 `fact_txn[payee]` by `[Gross Expense]`.

**Page 3 Budgets and refunds**
- Clustered bar: `[Budget Amount]` vs `[Budgeted Net Spend]` by category.
- **Heatmap:** Matrix, Rows `dim_category[category_name]`, Columns `dim_calendar[year_month]`, Values `[Utilisation %]`;
  conditional formatting > Background colour > Format by *Field value* > `[Status Colour]`.
- **PL/SQL alert table:** table of `budget_status` columns category, month, budget, net spend, status; filter status is not OK.
  (If connected to Oracle, use `budget_flag` instead.)
- Refunds by month: column chart of `[Refunds]` by `year_month`; card `[Refund Rate]`.

**Page 4 Category detail (drill-through)**
- Drill-through field `dim_category[category_name]`. Line chart `[Net Expense]` by month, table of transactions (date, payee, amount, wallet).

## 5. Check the model before you present
Put a table visual with `year_month`, `[Income]`, `[Net Expense]`, `[Net Savings]` next to the Oracle output of `sql/07_verify.sql`. Expected values:

| Month | Income | Net expense | Net savings |
|---|---|---|---|
| 2025-07 | 14224.0 | 17286.67 | -3062.67 |
| 2025-08 | 16890.64 | 16127.35 | 763.29 |
| 2025-09 | 28536.88 | 20161.24 | 8375.64 |
| 2025-10 | 16591.51 | 10585.8 | 6005.71 |
| 2025-11 | 14973.0 | 17136.39 | -2163.39 |
| 2025-12 | 16117.16 | 15329.87 | 787.29 |
| 2026-01 | 15647.0 | 20481.37 | -4834.37 |
| 2026-02 | 28389.0 | 18960.97 | 9428.03 |
| 2026-03 | 16987.21 | 16869.61 | 117.6 |
| 2026-04 | 14268.0 | 20356.4 | -6088.4 |
| 2026-05 | 15041.92 | 15494.8 | -452.88 |
| 2026-06 | 18921.54 | 10854.62 | 8066.92 |

Year totals: income INR 216,587.86, net expense INR 199,645.09, net savings INR 16,942.77.
Budget status: 50 BREACH, 64 WARNING, 54 OK.
