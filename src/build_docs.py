#!/usr/bin/env python3
"""Write README.md, docs/*.md and the Power BI guide/theme from the pipeline outputs."""
import json

import pandas as pd

from common import *  # noqa: F403

K = json.load(open(REPORTS / "kpis.json"))
INJ = json.load(open(KEY / "injection_counts.json"))
LOG = pd.read_csv(REPORTS / "data_quality_log.csv")
T = pd.read_csv(REPORTS / "test_results.csv")
REJ = pd.read_csv(DATA_CLEAN / "rejected_transactions.csv", keep_default_na=False)
MK = pd.read_csv(KEY / "monthly_totals.csv")
BS = pd.read_csv(REPORTS / "budget_status_expected.csv")
inr = lambda v, d=0: f"INR {v:,.{d}f}"
n_pass, n_tests = int((T.result == "PASS").sum()), len(T)
(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "powerbi").mkdir(exist_ok=True)


def md_table(df):
    h = "| " + " | ".join(df.columns) + " |\n|" + "|".join("---" for _ in df.columns) + "|\n"
    return h + "\n".join("| " + " | ".join(str(x) for x in r) + " |" for r in df.itertuples(index=False)) + "\n"


# ------------------------------------------------------------------ data quality report
rules = LOG[LOG.rule_id != "R24"].rename(columns={"rule_id": "Rule", "issue": "Issue", "action": "Action", "rows_affected": "Rows"})
rej = REJ.reject_reason.value_counts().rename_axis("Reason").reset_index(name="Rows")
dq = f"""# Data-quality report

Source: `data/raw/*.csv` (synthetic, seed 2026). Cleaning script: `src/clean_data.py`. Machine-readable log: `reports/data_quality_log.csv`.

## Row accounting
**{INJ['raw_rows']} raw transaction rows = {K['transactions']} clean rows + {len(REJ)} rejected rows.** Nothing is dropped silently:
every rejected row is saved in `data/clean/rejected_transactions.csv` with its source line number and a reason.

Budgets: {len(BS) + INJ['budget_duplicates']} raw rows -> {len(BS)} clean rows (14 categories x 12 months, {INJ['budget_duplicates']} duplicates removed).

## Rules applied
{md_table(rules)}
## Rejected rows by reason
{md_table(rej)}
## Categorisation coverage
{md_table(pd.DataFrame({'Source of category': ['TAGGED (hand-typed tag)', 'KEYWORD (merchant / note)', 'REFUND_LINK (inherited from purchase)', 'DEFAULT', 'SYSTEM (transfers)'],
                        'Rows': [int((pd.read_csv(DATA_CLEAN / 'transactions_clean.csv').category_source == s).sum()) for s in ['TAGGED', 'KEYWORD', 'REFUND_LINK', 'DEFAULT', 'SYSTEM']]}))}
Uncategorised expense is kept in every total: {inr(K['uncategorised_amount'], 2)} ({K['uncategorised_share_pct']:.2f}% of net spend).

## Reconciliation against the answer key
`data/answer_key/monthly_totals.csv` holds the true monthly totals produced before any defect was injected.
For all 12 months and the metrics income, gross expense, refunds, net expense, net savings and transaction count the cleaned data
matches the key to the paisa, as does every category-month and every wallet balance (`tests/run_tests.py`, group *Reconciliation*).

{md_table(MK.rename(columns={'month': 'Month', 'income': 'Income', 'gross_expense': 'Gross expense', 'refunds': 'Refunds', 'net_expense': 'Net expense', 'net_savings': 'Net savings', 'txn_count': 'Txns'}))}
"""
(ROOT / "docs" / "DATA_QUALITY_REPORT.md").write_text(dq, encoding="utf-8")

# ------------------------------------------------------------------ KPI definitions
kpi = """# KPI definitions

| KPI | Definition |
|---|---|
| Income | Sum of `INCOME` transactions (allowance, tuition, scholarship, other). Refunds and transfers are not income. |
| Gross expense | Sum of `EXPENSE` transactions. |
| Refunds | Sum of `REFUND` transactions, counted in the month the money is received. |
| Net expense | Gross expense - refunds. |
| Net savings | Income - net expense. |
| Savings rate | Net savings / income. |
| Budget utilisation | Net spend of a category in a month / that month's budget for the category. |
| Budget status | `OK` below 75 %; `WARNING` from 75 % up to and including 100 %; `BREACH` only above 100 %. |
| Allowance coverage | Parental allowance / net expense. |
| Self-earned share | (Income - allowance) / income. |
| Uncategorised share | Net spend in *Uncategorised* / total net expense. |
| Wallet balance | Opening balance + credits - debits (transfers included, because they move money between wallets). |

Month rule: a transaction belongs to the month of its timestamp. Filters are half-open (`>= 1st AND < 1st of next month`), never `BETWEEN 1st AND last day`.
"""
(ROOT / "docs" / "KPI_DEFINITIONS.md").write_text(kpi, encoding="utf-8")

# ------------------------------------------------------------------ data dictionary
dd = """# Data dictionary

## `data/clean/transactions_clean.csv` -> `FACT_TXN`
| Column | Meaning |
|---|---|
| txn_id | Unique id (TX00001 ...) |
| txn_ts | Timestamp to the second, `YYYY-MM-DD HH:MM:SS` |
| date_key | `YYYYMMDD`, joins to `DIM_CALENDAR` |
| wallet / mode | Bank Account, UPI Wallet, Cash, Canteen Card / UPI, Cash, Debit Card, Net Banking, Canteen Card, Unknown |
| txn_type | INCOME, EXPENSE, REFUND, TRANSFER_OUT, TRANSFER_IN |
| direction | DR for expense and transfer-out, CR otherwise |
| amount | Always positive, 2 decimals |
| payee, note | Cleaned merchant name, free text |
| category, category_source | Final category and how it was decided (TAGGED, KEYWORD, REFUND_LINK, DEFAULT, SYSTEM) |
| ref_txn_id | For a refund: the purchase it reverses |
| transfer_ref | Pairs the OUT and IN legs of one transfer |
| sign_fixed | Y if a negative expense amount was corrected |
| is_orphan_refund | Y if the refund's purchase is not in the data |

## Other tables
`dim_calendar` (365 days, 1 Jul 2025 - 30 Jun 2026), `dim_wallet`, `dim_category` (20), `dim_pay_mode` (6), `budgets_clean.csv` -> `MONTHLY_BUDGET` (168 rows),
`budget_status` (expected PL/SQL result), `monthly_summary`.
"""
(ROOT / "docs" / "DATA_DICTIONARY.md").write_text(dd, encoding="utf-8")

# ------------------------------------------------------------------ Power BI guide + theme
theme = {"name": "CampusPurse", "dataColors": ["#FF6B5B", "#FFB547", "#2BB3A3", "#7B5EA7", "#4C9BE8", "#E86AA6", "#8BC34A", "#FF9F68"],
         "background": "#FFF8F0", "foreground": "#2E2A3B", "tableAccent": "#7B5EA7"}
json.dump(theme, open(ROOT / "powerbi" / "CampusPurse_theme.json", "w"), indent=2)

mt = MK[["month", "income", "net_expense", "net_savings"]]
pbi = f"""# Power BI build guide (about 30-40 minutes)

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

{md_table(mt.rename(columns={'month': 'Month', 'income': 'Income', 'net_expense': 'Net expense', 'net_savings': 'Net savings'}))}
Year totals: income {inr(K['total_income'], 2)}, net expense {inr(K['net_expense'], 2)}, net savings {inr(K['net_savings'], 2)}.
Budget status: {K['budgets_breach']} BREACH, {K['budgets_warning']} WARNING, {K['budgets_ok']} OK.
"""
(ROOT / "powerbi" / "POWERBI_GUIDE.md").write_text(pbi, encoding="utf-8")

# ------------------------------------------------------------------ demo script + git
demo = f"""# Demo video script (about 5 minutes)

1. **Problem (30 s).** Student with allowance + tuition + scholarship; show `README.md` summary. Say what goes wrong with simple totals: refunds, own-wallet transfers, uncategorised, month-end timestamps.
2. **Data (45 s).** Open `data/raw/raw_transactions.csv`; point at three date formats, `Rs. 450`, `-250`, blank modes. Run `python src/clean_data.py`; show `reports/data_quality_log.csv` and `{INJ['raw_rows']} = {K['transactions']} + {len(REJ)}`.
3. **Tests (30 s).** `python tests/run_tests.py` -> {n_pass} of {n_tests} pass. Open `reports/test_results.csv`.
4. **Oracle (90 s).** Run `01_schema` ... `05_trigger`, then `EXEC pkg_budget_guard.check_all`. Show `07_verify.sql` monthly totals equal the answer key. Run `08_plsql_tests.sql` -> all PASS. Insert one expense that crosses 100 % and show the new `BUDGET_FLAG` row.
5. **Power BI (90 s).** Overview page: category donut, trend line, slicers. Heatmap page: breaches. Drill-through into Food Outside.
6. **Insights and limits (30 s).** Savings rate {K['savings_rate_pct']:.1f}% and the scholarship effect; synthetic data; next steps.
"""
(ROOT / "docs" / "DEMO_VIDEO_SCRIPT.md").write_text(demo, encoding="utf-8")

git = """# Pushing to GitHub

Create an empty repository named `personal_expense_tracker_project` on github.com (no README), then, inside this folder:

```bash
git init
git add .
git commit -m "Add student expense tracker: data pipeline, Oracle SQL/PL-SQL, tests, report"
git branch -M main
git remote add origin https://github.com/<your-username>/personal_expense_tracker_project.git
git push -u origin main
```
If the repository already has files: `git pull origin main --allow-unrelated-histories` first, resolve conflicts, then push.

Add the Power BI file and your demo-video link afterwards:
```bash
git add powerbi/CampusPurse_Dashboard.pbix README.md
git commit -m "Add Power BI dashboard and demo link"
git push
```
Keep commits honest: commit as you finish real pieces of work; do not rewrite dates or history.
"""
(ROOT / "docs" / "GIT_PUSH.md").write_text(git, encoding="utf-8")

# ------------------------------------------------------------------ README
worst = ", ".join(f"{c} ({n})" for c, n in list(K["breach_by_category"].items())[:3])
readme = f"""# CampusPurse - Student Expense Tracker and Budget Dashboard

Personal-finance analytics for a college student on a monthly allowance: **Python** cleaning and categorisation, an **Oracle** star schema with **SQL views and a PL/SQL budget guard**, and a **Power BI** dashboard model.
Data-science training project - *Banking and Finance*. **All data is synthetic**; no real personal or bank data is used.

## Headline results (1 Jul 2025 - 30 Jun 2026)
| | |
|---|---|
| Transactions | {K['transactions']} clean (from {INJ['raw_rows']} raw, {len(REJ)} rejected with reasons) |
| Income / net expense | {inr(K['total_income'], 2)} / {inr(K['net_expense'], 2)} |
| Net savings / savings rate | {inr(K['net_savings'], 2)} / {K['savings_rate_pct']:.2f}% ({K['months_negative_savings']} deficit months) |
| Budget status (168 category-months) | {K['budgets_breach']} BREACH, {K['budgets_warning']} WARNING, {K['budgets_ok']} OK |
| Most-breached categories | {worst} |
| Refunds | {K['refunds_count']} totalling {inr(K['refunds_amount'], 2)} |
| Uncategorised spend | {inr(K['uncategorised_amount'], 2)} ({K['uncategorised_share_pct']:.2f}% of net spend) |
| Tests | {n_pass} of {n_tests} pass |

## Project structure
```
data/raw/          dirty source CSVs (generated)        data/clean/   cleaned tables + rejected rows
data/answer_key/   true totals used to prove cleaning   reports/      PDF report, charts, KPIs, test results, quality log
src/               generate, clean, categorise, budget engine, analysis, SQL load builder, diagrams, report, docs
sql/               01 schema  02 load  03 views  04 package  05 trigger  06 queries  07 verify  08 PL/SQL tests
powerbi/           model-ready tables, theme, POWERBI_GUIDE.md (relationships, 23 DAX measures, pages)
tests/run_tests.py {n_tests} automated checks            docs/         KPI definitions, data dictionary, quality report, demo script
```

## Run it
```bash
pip install -r requirements.txt
bash run_pipeline.sh            # generate -> clean -> analyse -> SQL scripts -> diagrams -> tests -> report -> docs
```
Oracle (19c or later, e.g. Oracle Free in Docker), in SQL*Plus / SQLcl / SQL Developer:
```sql
@sql/01_schema.sql
@sql/02_load_data.sql
@sql/03_views.sql
@sql/04_pkg_budget_guard.sql
EXEC pkg_budget_guard.check_all
COMMIT;
@sql/05_trigger.sql          -- create after the bulk load
@sql/07_verify.sql           -- compare with data/answer_key/*.csv
@sql/08_plsql_tests.sql      -- every line should say PASS
@sql/06_queries.sql          -- business questions
```
Power BI: follow `powerbi/POWERBI_GUIDE.md`.

## Rules in one place
- **Month filter:** `>= 1st AND < 1st of next month` (a payment at 23:59:59 on the last day stays in its month).
- **Net spend** = expenses - refunds, refunds counted when received; transfers between own wallets are neither income nor expense.
- **Budget status:** OK < 75 %, WARNING 75-100 % (exactly 100 % included), BREACH > 100 %.
- **Uncategorised** is a real category and is included in every total.

## Requirement checklist
| Required deliverable | Where | Status |
|---|---|---|
| Problem statement and KPI definitions | report section 2-3, `docs/KPI_DEFINITIONS.md` | done |
| ER / star-schema diagram | report Figure 2, `reports/charts/d2_er_diagram.png` | done |
| Python cleaning script | `src/clean_data.py`, `src/categorise.py` | done, tested |
| Oracle SQL scripts (DDL, load, queries, views) | `sql/01`-`07` | written; run them on your Oracle |
| PL/SQL budget check | `sql/04`, `sql/05`, `sql/08` | written; run `08` on your Oracle |
| Power BI `.pbix` with slicers and drill-down | `powerbi/` | **you build it** from the guide |
| Data-quality report | `docs/DATA_QUALITY_REPORT.md`, `reports/data_quality_log.csv` | done |
| Insights summary | report section 12 | done |
| README | this file | done |
| GitHub repository | `docs/GIT_PUSH.md` | **you push it** |
| Demo video | `docs/DEMO_VIDEO_SCRIPT.md` | **you record it** |

## Honest scope note
The Python pipeline and all {n_tests} tests were executed. The Oracle scripts were not executed when this project was generated; they are validated statically (row counts and total amount of the INSERT script equal the clean data) and by `sql/07_verify.sql` / `sql/08_plsql_tests.sql`, which you must run on your own Oracle database before submission.
"""
(ROOT / "README.md").write_text(readme, encoding="utf-8")
print("docs written")
