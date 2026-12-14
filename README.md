# CampusPurse - Student Expense Tracker and Budget Dashboard

Personal-finance analytics for a college student on a monthly allowance: **Python** cleaning and categorisation, an **Oracle** star schema with **SQL views and a PL/SQL budget guard**, and a **Power BI** dashboard model.
Data-science training project - *Banking and Finance*. **All data is synthetic**; no real personal or bank data is used.

## Headline results (1 Jul 2025 - 30 Jun 2026)
| | |
|---|---|
| Transactions | 638 clean (from 671 raw, 33 rejected with reasons) |
| Income / net expense | INR 216,587.86 / INR 199,645.09 |
| Net savings / savings rate | INR 16,942.77 / 7.82% (5 deficit months) |
| Budget status (168 category-months) | 50 BREACH, 64 WARNING, 54 OK |
| Most-breached categories | Food Outside (7), Shopping & Clothing (7), Gifts & Events (7) |
| Refunds | 23 totalling INR 8,416.35 |
| Uncategorised spend | INR 5,664.89 (2.84% of net spend) |
| Tests | 38 of 38 pass |

## Project structure
```
data/raw/          dirty source CSVs (generated)        data/clean/   cleaned tables + rejected rows
data/answer_key/   true totals used to prove cleaning   reports/      PDF report, charts, KPIs, test results, quality log
src/               generate, clean, categorise, budget engine, analysis, SQL load builder, diagrams, report, docs
sql/               01 schema  02 load  03 views  04 package  05 trigger  06 queries  07 verify  08 PL/SQL tests
powerbi/           model-ready tables, theme, POWERBI_GUIDE.md (relationships, 23 DAX measures, pages)
tests/run_tests.py 38 automated checks            docs/         KPI definitions, data dictionary, quality report, demo script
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
The Python pipeline and all 38 tests were executed. The Oracle scripts were not executed when this project was generated; they are validated statically (row counts and total amount of the INSERT script equal the clean data) and by `sql/07_verify.sql` / `sql/08_plsql_tests.sql`, which you must run on your own Oracle database before submission.
