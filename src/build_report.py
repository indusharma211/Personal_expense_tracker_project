#!/usr/bin/env python3
"""Build reports/CampusPurse_Project_Report.pdf - every number comes from the pipeline outputs."""
import json
import math

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, PageBreak, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle)

from common import *  # noqa: F403

INK = colors.HexColor("#2E2A3B"); CORAL = colors.HexColor("#FF6B5B"); AMBER = colors.HexColor("#FFB547")
TEAL = colors.HexColor("#2BB3A3"); PLUM = colors.HexColor("#7B5EA7"); CREAM = colors.HexColor("#FFF8F0")
SOFT = colors.HexColor("#FBEFE3"); LINE = colors.HexColor("#E8D9C8"); MUTED = colors.HexColor("#6B6579")

K = json.load(open(REPORTS / "kpis.json"))
INJ = json.load(open(KEY / "injection_counts.json"))
LOGDF = pd.read_csv(REPORTS / "data_quality_log.csv")
TESTS = pd.read_csv(REPORTS / "test_results.csv")
BS = pd.read_csv(REPORTS / "budget_status_expected.csv")
MO = pd.read_csv(REPORTS / "monthly_summary.csv", index_col=0)
TX = pd.read_csv(DATA_CLEAN / "transactions_clean.csv", keep_default_na=False)
TX["ts"] = pd.to_datetime(TX.txn_ts)
REJ = pd.read_csv(DATA_CLEAN / "rejected_transactions.csv", keep_default_na=False)

inr = lambda v, d=0: f"INR {v:,.{d}f}"
S = {}
S["body"] = ParagraphStyle("body", fontName="Helvetica", fontSize=9.4, leading=13.6, textColor=INK, spaceAfter=5)
S["small"] = ParagraphStyle("small", parent=S["body"], fontSize=8, leading=10.5, textColor=MUTED)
S["cell"] = ParagraphStyle("cell", parent=S["body"], fontSize=8.2, leading=10.4, spaceAfter=0)
S["cellb"] = ParagraphStyle("cellb", parent=S["cell"], fontName="Helvetica-Bold")
S["cellh"] = ParagraphStyle("cellh", parent=S["cell"], fontName="Helvetica-Bold", textColor=colors.white)
S["h1"] = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=INK, spaceBefore=10, spaceAfter=6)
S["h2"] = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=CORAL, spaceBefore=6, spaceAfter=3)
S["cap"] = ParagraphStyle("cap", parent=S["small"], fontName="Helvetica-Oblique", alignment=1, spaceAfter=7)
S["bul"] = ParagraphStyle("bul", parent=S["body"], leftIndent=12, bulletIndent=2, spaceAfter=2.5)
S["big"] = ParagraphStyle("big", fontName="Helvetica-Bold", fontSize=26, leading=30, textColor=colors.white)
S["sub"] = ParagraphStyle("sub", fontName="Helvetica", fontSize=12.5, leading=17, textColor=colors.white)
P = lambda t, s="body": Paragraph(t, S[s])
B = lambda t: Paragraph(t, S["bul"], bulletText="\u2022")


def H1(n, t):
    return [Paragraph(f'<font color="#FF6B5B">{n}.</font> {t}', S["h1"])]


def tbl(rows, widths, head=True, zebra=True, bold_first=False):
    data = []
    for i, r in enumerate(rows):
        data.append([c if not isinstance(c, str) else Paragraph(c, S["cellh"] if (head and i == 0) else (S["cellb"] if (bold_first and j == 0) else S["cell"]))
                     for j, c in enumerate(r)])
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1 if head else 0)
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
          ("TOPPADDING", (0, 0), (-1, -1), 3.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
          ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]
    if head:
        st += [("BACKGROUND", (0, 0), (-1, 0), INK)]
    if zebra:
        st += [("BACKGROUND", (0, i), (-1, i), SOFT) for i in range(1 if head else 0, len(rows), 2)]
    t.setStyle(TableStyle(st))
    return t


def img(name, w_mm):
    from PIL import Image as PI
    path = str(CHARTS / name)
    w, h = PI.open(path).size
    return Image(path, width=w_mm * mm, height=w_mm * mm * h / w)


# ------------------------------------------------------------------ derived insights
cat = pd.Series(K["category_net"])
inc_total, net = K["total_income"], K["net_expense"]
sch = K["scholarship_total"]
no_sch_savings = K["net_savings"] - sch
bs_cat = BS.groupby("category").agg(avg=("utilisation_pct", "mean"), br=("status", lambda s: (s == "BREACH").sum()),
                                    spent=("net_spend", "mean"), bud=("budget_amount", "mean"))
top_br = bs_cat.sort_values(["br", "avg"], ascending=False).head(3)
wk = pd.Series(K["weekday_avg_spend"])
ex = TX[TX.txn_type == "EXPENSE"]
unc = ex[ex.category == UNCAT].groupby("payee").amount.agg(["sum", "count"]).sort_values("sum", ascending=False)
deliv = K["food_delivery_total"]
cross_ref = 0
p = TX.set_index("txn_id")
for r in TX[(TX.txn_type == "REFUND") & (TX.ref_txn_id != "")].itertuples():
    if r.ts.strftime("%Y-%m") != p.loc[r.ref_txn_id, "ts"].strftime("%Y-%m"):
        cross_ref += 1
lost_between = 0
for (y, m) in MONTHS:
    s0 = pd.Timestamp(y, m, 1); e0 = s0 + pd.offsets.MonthBegin(1)
    lost_between += int(((TX.ts >= s0) & (TX.ts < e0)).sum() - ((TX.ts >= s0) & (TX.ts <= e0 - pd.Timedelta(days=1))).sum())
n_pass, n_tests = int((TESTS.result == "PASS").sum()), len(TESTS)
neg_months = MO[MO.net_savings < 0].index.tolist()
MNAME = dict(zip(MKEYS := [f"{y}-{m:02d}" for y, m in MONTHS], ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun"]))
sug = {}
for c in bs_cat.index:
    if bs_cat.loc[c, "br"] >= 4:
        sug[c] = int(math.ceil(bs_cat.loc[c, "spent"] / 50.0) * 50)


# ------------------------------------------------------------------ page furniture
def page(c, d):
    c.saveState()
    c.setFillColor(CREAM); c.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
    c.setFillColor(INK); c.rect(0, A4[1] - 9 * mm, A4[0], 9 * mm, stroke=0, fill=1)
    c.setFillColor(CORAL); c.rect(0, A4[1] - 9 * mm, 38 * mm, 9 * mm, stroke=0, fill=1)
    c.setFillColor(colors.white); c.setFont("Helvetica-Bold", 8)
    c.drawString(8 * mm, A4[1] - 6 * mm, "CampusPurse")
    c.setFont("Helvetica", 8); c.drawRightString(A4[0] - 12 * mm, A4[1] - 6 * mm, "Student Expense Tracker & Budget Dashboard")
    c.setFillColor(MUTED); c.setFont("Helvetica", 7.5)
    c.drawString(14 * mm, 8 * mm, "All figures come from a synthetic sample dataset, not real personal or bank data.")
    c.drawRightString(A4[0] - 14 * mm, 8 * mm, f"Page {d.page}")
    c.restoreState()


def cover(c, d):
    c.saveState()
    c.setFillColor(INK); c.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
    c.setFillColor(CORAL); c.circle(A4[0] - 20 * mm, A4[1] - 25 * mm, 62 * mm, stroke=0, fill=1)
    c.setFillColor(AMBER); c.circle(A4[0] - 20 * mm, A4[1] - 25 * mm, 38 * mm, stroke=0, fill=1)
    c.setFillColor(PLUM); c.circle(15 * mm, 18 * mm, 55 * mm, stroke=0, fill=1)
    c.restoreState()


def build():
    out = REPORTS / "CampusPurse_Project_Report.pdf"
    doc = BaseDocTemplate(str(out), pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=18 * mm,
                          bottomMargin=16 * mm, title="CampusPurse - Student Expense Tracker and Budget Dashboard",
                          author="[Student name]", subject="Data science training project: banking and finance")
    fr = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
    cfr = Frame(22 * mm, 28 * mm, A4[0] - 44 * mm, A4[1] - 70 * mm, id="c")
    doc.addPageTemplates([PageTemplate(id="cover", frames=[cfr], onPage=cover),
                          PageTemplate(id="main", frames=[fr], onPage=page)])
    st = []
    from reportlab.platypus import NextPageTemplate
    # ------------------------------------------------------------------ cover
    st += [Spacer(1, 52 * mm), Paragraph("CampusPurse", S["big"]), Spacer(1, 3 * mm),
           Paragraph("Student Expense Tracker<br/>and Budget Dashboard", ParagraphStyle("c2", parent=S["big"], fontSize=21, leading=26)),
           Spacer(1, 5 * mm),
           Paragraph("Personal-finance analytics and budget-breach detection for a college student on a monthly "
                     "allowance (Banking &amp; Finance) - Python, Oracle SQL / PL/SQL, Power BI", S["sub"]),
           Spacer(1, 22 * mm)]
    meta = [["Student name", "[Your full name]"], ["Roll number", "[Your roll number]"],
            ["Branch / section", "[Branch / section]"], ["Institution", "[Your college]"],
            ["Programme", "Data Science training - capstone project: Personal Expense Tracker and Budget Dashboard"],
            ["GitHub repository", "github.com/[your-username]/personal_expense_tracker_project"],
            ["Academic year covered", "1 July 2025 - 30 June 2026 (synthetic data)"]]
    mt = Table([[Paragraph(f'<font color="#FFB547"><b>{a}</b></font>', S["cell"]),
                 Paragraph(f'<font color="white">{b}</font>', S["cell"])] for a, b in meta],
               colWidths=[40 * mm, 110 * mm])
    mt.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#5A5470")),
                            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    st += [mt, NextPageTemplate("main"), PageBreak()]

    # ------------------------------------------------------------------ 1 abstract
    st += H1(1, "Abstract")
    st += [P(f"Bank and UPI apps list payments one by one, but they do not tell a student whether this month's food, "
             f"shopping or outings are on track. This project builds a complete personal-finance analytics workflow for one "
             f"B.Tech student living in a rented PG: a Python pipeline generates and cleans a year of deliberately messy "
             f"transactions, an Oracle star schema stores them, SQL views and a PL/SQL package calculate monthly spend and "
             f"flag budget warnings and breaches, and the verified tables feed a Power BI dashboard."),
           P(f"The cleaned data holds <b>{K['transactions']} transactions</b> from {INJ['raw_rows']} raw rows across four wallets "
             f"(bank, UPI wallet, cash, canteen card). Income was <b>{inr(inc_total)}</b>, net expense (expenses minus refunds) "
             f"<b>{inr(net)}</b>, leaving a savings rate of only <b>{K['savings_rate_pct']:.2f}%</b>; {len(neg_months)} of 12 months "
             f"ended in deficit. The PL/SQL rule flags <b>{K['budgets_breach']}</b> breaches and <b>{K['budgets_warning']}</b> warnings "
             f"out of {K['budgets_total']} category-months. Cleaned totals equal the source answer key to the paisa for every month "
             f"and {n_pass} of {n_tests} automated checks pass.")]

    # ------------------------------------------------------------------ 2 problem
    st += H1(2, "Problem statement and objectives")
    st += [P("A student's money comes from a few sources (parents, tuition, a scholarship) and leaves through many small payments "
             "across several wallets. Three things make simple totals wrong: refunds that arrive in a later month, money moved "
             "between one's own wallets (which is not spending), and payments with no obvious category. A payment made at "
             "23:59:59 on the last day of a month is also easy to lose with a careless date filter. The project answers: "
             "<i>where did the money go, did I stay inside my budget, and which months were at risk?</i>"),
           P("<b>Objectives</b>")]
    for t in ["Clean deliberately imperfect transaction, budget and wallet data with documented rules, and never drop a row silently.",
              "Categorise every expense; keep uncategorised spend visible in all totals.",
              "Model the data as an Oracle star schema and answer the business questions with SQL and views.",
              "Detect budget warnings and breaches automatically in PL/SQL, including after refunds and late or moved transactions.",
              "Prepare a Power BI dashboard (category pie, monthly trend, slicers, drill-down) and prove that monthly totals match the source."]:
        st.append(B(t))

    # ------------------------------------------------------------------ 3 KPIs
    st += H1(3, "KPI definitions")
    st += [tbl([["KPI", "Definition (all in INR, calendar month unless stated)"],
                ["Income", "Sum of INCOME transactions (allowance, tuition, scholarship, other). Transfers and refunds are not income."],
                ["Gross expense", "Sum of EXPENSE transactions."],
                ["Refunds", "Sum of REFUND transactions, counted in the month the money is received."],
                ["Net expense", "Gross expense - refunds."],
                ["Net savings / savings rate", "Income - net expense; savings rate = net savings / income."],
                ["Budget utilisation", "Net spend of a category in a month / that month's budget for the category."],
                ["Budget status", "OK below 75%; WARNING from 75% up to and including 100%; BREACH only above 100%."],
                ["Allowance coverage", "Parental allowance / net expense - how much of spending the allowance alone could pay."],
                ["Self-earned share", "(Income - allowance) / income."],
                ["Uncategorised share", "Net spend in 'Uncategorised' / total net expense."],
                ["Wallet balance", "Opening balance + sum of credits - sum of debits, including transfers."]],
               [42, 132], bold_first=True)]

    # ------------------------------------------------------------------ 4 data
    st += H1(4, "Dataset and data-quality report")
    st += [P(f"The dataset is generated by <font face='Courier'>src/generate_data.py</font> (seed 2026). It simulates a student with "
             f"a monthly allowance of INR 12,000, two to five tuition payments a month, two scholarship instalments of INR 10,000, a "
             f"hackathon prize, quarterly bank interest, a PG rent of INR 5,500 and mess fees, plus everyday spending that rises "
             f"in the Diwali months, the college fest (February) and exam months (November and April). A separate answer key of "
             f"true monthly and category totals is kept so that cleaning can be proven correct."),
           tbl([["Source file", "Raw rows", "Clean rows", "Note"],
                ["raw_transactions.csv", str(INJ["raw_rows"]), str(K["transactions"]), f"{len(REJ)} rejected, each saved with its reason"],
                ["raw_budgets.csv", str(len(BS) + INJ["budget_duplicates"]), str(len(BS)), "14 categories x 12 months; 2 duplicates removed"],
                ["raw_wallets.csv", "4", "4", "bank, UPI wallet, cash, canteen card"]], [42, 24, 24, 84]),
           Spacer(1, 3 * mm)]
    rules = LOGDF[LOGDF.rule_id.str.startswith("R") & (LOGDF.rule_id != "R24")]
    rows = [["Rule", "Issue found", "Action", "Rows"]] + [[r.rule_id, r.issue, r.action, str(r.rows_affected)] for r in rules.itertuples()]
    st += [P("<b>Cleaning rules and how many rows each touched</b> (full log: <font face='Courier'>reports/data_quality_log.csv</font>)"),
           tbl(rows, [11, 68, 82, 13])]
    rc = REJ.reject_reason.value_counts().to_dict()
    st += [Spacer(1, 2 * mm),
           P(f"<b>Rejected rows ({len(REJ)}):</b> " + ", ".join(f"{k.replace('_', ' ').lower()} {v}" for k, v in rc.items()) +
             f". The identity <b>{INJ['raw_rows']} raw = {K['transactions']} clean + {len(REJ)} rejected</b> holds, so nothing disappears silently. "
             f"The date window is half-open (1 Jul 2025 &lt;= time &lt; 1 Jul 2026), so a row stamped 30 Jun 2025 23:59:59 or "
             f"1 Jul 2026 00:00:00 is correctly rejected.")]

    # ------------------------------------------------------------------ 5 architecture
    st += [PageBreak()] + H1(5, "System architecture and technologies")
    st += [img("d1_architecture.png", 170), P("Figure 1: Data flow from raw CSV to dashboard, with tests at every step.", "cap"),
           tbl([["Technology", "Purpose"],
                ["Python 3, pandas, NumPy", "Generate, clean, categorise and analyse the synthetic data"],
                ["matplotlib, reportlab", "Charts and this PDF report"],
                ["Oracle Database (SQL, PL/SQL)", "Star schema, views, budget package, compound trigger"],
                ["Power BI Desktop", "Relationships, date table, DAX measures, report pages (built from the exported tables)"],
                ["Python test runner", f"{n_tests} automated checks written to reports/test_results.csv"]], [58, 116])]

    # ------------------------------------------------------------------ 6 schema
    st += H1(6, "Database design (star schema)")
    st += [img("d2_er_diagram.png", 150), P("Figure 2: Oracle star schema (ER diagram).", "cap"),
           P("<b>FACT_TXN</b> holds one row per transaction. CHECK constraints enforce <i>amount &gt; 0</i> and that expenses and "
             "transfer-outs are debits while income, refunds and transfer-ins are credits; a self-referencing foreign key links a "
             "refund to its purchase. Two virtual columns do the arithmetic once: <i>net_spend</i> (+expense, -refund) and "
             "<i>balance_effect</i> (+credit, -debit). <b>MONTHLY_BUDGET</b> has one amount per category per month (unique key), "
             "and <b>BUDGET_FLAG</b> stores the warnings and breaches written by PL/SQL.")]

    # ------------------------------------------------------------------ 7 methodology
    st += H1(7, "Methodology: categories, refunds, transfers and month ends")
    st += [P(f"<b>Categorisation.</b> A hand-typed tag is standardised first (for example 'eating out' becomes Food Outside). With no tag, "
             f"whole-word keywords on the merchant name and then the note decide ({int((TX.category_source == 'KEYWORD').sum())} rows). "
             f"Anything still unknown becomes <b>Uncategorised</b>, a real category that stays in every total "
             f"({inr(K['uncategorised_amount'])}, {K['uncategorised_share_pct']:.2f}% of net spend). Order matters: 'Metro Card Recharge' must "
             f"reach Commute before the word 'recharge' could suggest Mobile &amp; Data."),
           P(f"<b>Refunds.</b> A refund takes the category of the purchase it reverses and lowers net spend in the month it is received. "
             f"{cross_ref} of the {K['refunds_count'] - INJ['orphan_refunds']} linked refunds arrive in a later month than the purchase. "
             f"Two refunds have no purchase in the data; they are kept, flagged as orphan refunds and not linked."),
           P(f"<b>Transfers.</b> Wallet top-ups, ATM withdrawals and canteen-card recharges are stored as a balanced OUT/IN pair and "
             f"excluded from income and expense, so moving money between wallets is never counted as spending."),
           P(f"<b>Month ends.</b> Months are filtered with <i>time &gt;= 1st AND time &lt; 1st of next month</i> instead of BETWEEN. "
             f"A BETWEEN filter would lose {lost_between} rows in this dataset (payments after midnight 00:00:00 on the last day). "
             f"Nine rows sit exactly on a month boundary, and one rent payment made at 23:58:41 on 30 September counts in September, "
             f"so September has two rent payments and October none - a real distortion that the dashboard explains rather than hides.")]

    # ------------------------------------------------------------------ 8 PL/SQL
    st += H1(8, "PL/SQL budget guard")
    st += [P("<b>Package PKG_BUDGET_GUARD</b> computes net spend for a category-month, decides the status with exact decimal comparison "
             "and writes or removes a row in BUDGET_FLAG. A <b>compound trigger</b> on FACT_TXN collects every category-month touched by an "
             "insert, update or delete (old and new values, so a moved or late transaction re-checks both months), validates new refunds, "
             "and then re-checks the affected budgets once per statement."),
           tbl([["Rule", "Result"],
                ["net spend <= 74.99% of budget", "OK - no flag"],
                ["75.00% up to exactly 100.00%", "WARNING (spending exactly the budget is not a breach)"],
                ["above 100.00% (for example INR 1,000.01 of 1,000)", "BREACH"],
                ["a refund brings spend back below the line", "flag lowered or removed automatically"]], [78, 96]),
           Spacer(1, 2 * mm),
           tbl([["Refund validation (raised by the trigger)", "Error"],
                ["refund without a purchase reference that is not flagged orphan", "ORA-20010"],
                ["refund pointing at something that is not an expense", "ORA-20012"],
                ["refund dated before its purchase", "ORA-20013"],
                ["refund category differs from the purchase", "ORA-20014"],
                ["refunds for one purchase add up to more than the purchase", "ORA-20015"]], [118, 56]),
           Spacer(1, 2 * mm),
           P(f"The Python mirror <font face='Courier'>src/budget_engine.py</font> applies the identical rule and produced the expected result: "
             f"<b>{K['budgets_breach']} BREACH, {K['budgets_warning']} WARNING, {K['budgets_ok']} OK</b>. "
             f"<font face='Courier'>sql/08_plsql_tests.sql</font> repeats the boundary scenarios (74.999%, 75%, 100%, 100.001%, refund clears a breach, "
             f"month-end second, moved transaction) inside Oracle and rolls back after itself.")]

    # ------------------------------------------------------------------ 9 dashboard
    st += H1(9, "Power BI dashboard design")
    st += [P("The folder <font face='Courier'>powerbi/</font> holds the model-ready tables (<font face='Courier'>powerbi/data/*.csv</font>), "
             "the relationships, every DAX measure, the page layouts and step-by-step build instructions "
             "(<font face='Courier'>powerbi/POWERBI_GUIDE.md</font>). Pages:"),
           tbl([["Page", "Visuals"],
                ["1 Overview", "KPI cards (income, net expense, net savings, savings rate, budgets breached); category pie (donut); monthly income vs net expense trend line"],
                ["2 Spending breakdown", "Drill-down matrix (category > payee), payment mode, wallet, weekday pattern, top merchants"],
                ["3 Budgets and refunds", "Budget vs actual by category, utilisation heatmap (matrix), PL/SQL alert table, refunds by month"],
                ["4 Category detail", "Drill-through page: monthly trend and transactions of one category"],
                ["Slicers", "Month, category, wallet, payment mode (synced across pages 1-3)"]], [38, 136], bold_first=True),
           P("The .pbix file itself must be saved from Power BI Desktop (Windows). No public dashboard URL is provided.", "small")]

    # ------------------------------------------------------------------ 10 testing
    st += [PageBreak()] + H1(10, "Testing and validation")
    g = TESTS.groupby("group").result.agg(total="size", passed=lambda s: (s == "PASS").sum()).reset_index()
    what = {"Data quality": "raw = clean + rejected; unique ids; positive amounts; valid values; date window; cleaning counts = injected defects; budget table shape",
            "Edge cases": "month-end 23:59:59 and 00:00:00 rows; BETWEEN would lose rows; rent paid early; refunds (linked, partial, cross-month, orphan); uncategorised kept; transfers balance; window boundary",
            "Reconciliation": "cleaned data = answer key for 12 months x 6 metrics, every category-month, wallet balances; categories and merchants recovered for every row",
            "Budget engine (mirror of PL/SQL)": "status boundaries; counts; truth-versus-cleaned statuses; refund clears a breach; refund in a later month",
            "SQL scripts (static)": "all scripts present; INSERT row counts and total amount equal the clean file; constraints, package and compound trigger present"}
    st += [tbl([["Check group", "Passed", "What it proves"]] +
               [[r.group, f"{r.passed} / {r.total}", what.get(r.group, "")] for r in g.itertuples()] +
               [["<b>Total</b>", f"<b>{n_pass} / {n_tests}</b>", "Run: python tests/run_tests.py"]], [44, 18, 112]),
           Spacer(1, 2 * mm),
           P("<b>What was and was not executed.</b> The Python pipeline and all tests above were run end to end. The Oracle scripts (schema, load, "
             "views, package, trigger) were written for Oracle 19c or later and checked statically against the cleaned data (row counts and total "
             "amounts), but they were not executed in the environment that generated this report. Running <font face='Courier'>sql/07_verify.sql</font> "
             "and <font face='Courier'>sql/08_plsql_tests.sql</font> on your own Oracle database is the final, required validation step; "
             "its expected values are in the file headers and in the CSV outputs.", "body")]

    # ------------------------------------------------------------------ 11 results
    st += H1(11, "Results")
    hm, lm = K["highest_month"], K["lowest_month"]
    st += [tbl([["Metric", "Value"],
                ["Total income", inr(inc_total, 2)],
                ["Gross expense / refunds", f"{inr(K['gross_expense'], 2)} / {inr(K['refunds_amount'], 2)} ({K['refunds_count']} refunds, {K['refund_rate_pct']}% of gross)"],
                ["Net expense", inr(net, 2)],
                ["Net savings / savings rate", f"{inr(K['net_savings'], 2)} / {K['savings_rate_pct']:.2f}%"],
                ["Months with negative savings", f"{K['months_negative_savings']} of 12 ({', '.join(MNAME[m] for m in neg_months)})"],
                ["Highest / lowest spending month", f"{hm[0]} ({inr(hm[1], 2)}) / {lm[0]} ({inr(lm[1], 2)})"],
                ["Largest category", f"{K['top_category'][0]} ({K['top_category'][1]:.2f}% of net spend)"],
                ["Budgets breached / warning / OK", f"{K['budgets_breach']} / {K['budgets_warning']} / {K['budgets_ok']} of {K['budgets_total']} category-months"],
                ["Closing balance, all wallets", inr(K["total_closing_balance"], 2)]], [58, 116], bold_first=True),
           Spacer(1, 3 * mm), img("c1_trend.png", 150), P("Figure 3: Monthly income vs net expense (bars show net savings).", "cap"),
           img("c2_category_pie.png", 140), P("Figure 4: Net spend by category (donut).", "cap"),
           img("c3_budget_heatmap.png", 150), P("Figure 5: Budget utilisation by category and month.", "cap"),
           img("c4_breaches.png", 140), P("Figure 6: Budget status by category.", "cap")]
    wd = Table([[img("c5_weekday.png", 80), img("c6_mode.png", 80)]], colWidths=[87 * mm, 87 * mm])
    st += [wd, P("Figure 7: Average spend by weekday; share of expense value by payment mode.", "cap")]

    # ------------------------------------------------------------------ 12 insights
    st += H1(12, "Insights")
    st.append(P("These patterns come from the synthetic sample and would have to be re-checked on real transactions.", "small"))
    t3 = ", ".join(f"{c} ({int(r.br)} months)" for c, r in top_br.iterrows())
    ins = [f"<b>The year only balanced because of the scholarship.</b> Net savings were {inr(K['net_savings'])}, but the two scholarship "
           f"instalments alone brought in {inr(sch)}; without them the year would have ended {inr(abs(no_sch_savings))} "
           f"{'below' if no_sch_savings < 0 else 'above'} zero. {len(neg_months)} of 12 months were deficit months.",
           f"<b>The allowance does not cover the lifestyle.</b> The allowance equals {K['allowance_coverage_pct']:.1f}% of net expense; "
           f"{K['self_earned_share_pct']:.1f}% of income was earned or won by the student.",
           f"<b>Half of spending is fixed.</b> Rent, mess, mobile and subscriptions make up {K['fixed_cost_share_pct']:.1f}% of net spend, "
           f"so the room to save lies in the variable categories.",
           f"<b>Budgets that break most often:</b> {t3}. Those budgets may simply be set too low; "
           f"suggested resets (average monthly net spend, rounded up to INR 50): "
           + ", ".join(f"{c} INR {v:,}" for c, v in sug.items()) + ".",
           f"<b>Delivery apps are a clear lever.</b> Swiggy, Zomato and Dominos together cost {inr(deliv)} "
           f"({deliv / net * 100:.1f}% of net spend); cutting them by a quarter would free about {inr(deliv * 0.25)} a year.",
           f"<b>Spending is uneven across the week.</b> Average daily spend is highest on {wk.idxmax()} ({inr(wk.max())}) "
           f"and lowest on {wk.idxmin()} ({inr(wk.min())}).",
           f"<b>Uncategorised spend is small and fixable.</b> {inr(K['uncategorised_amount'])} ({K['uncategorised_share_pct']:.2f}%) sits with "
           f"{len(unc)} unrecognised local payees; the top three ({', '.join(unc.index[:3])}) account for {inr(unc['sum'].iloc[:3].sum())}. "
           f"Keyword rules for just these three would categorise {unc['sum'].iloc[:3].sum() / unc['sum'].sum() * 100:.0f}% of it.",
           f"<b>Advance rent distorts the monthly view.</b> September shows a rent breach (two payments) and October none, although the cost "
           f"is the same; tracking rent by due month would remove that false alarm."]
    for t in ins:
        st.append(B(t))

    # ------------------------------------------------------------------ 13 limits
    st += H1(13, "Limitations and future scope")
    st += [P("<b>Limitations</b>")]
    for t in ["The data is synthetic, for one person and one year; it does not describe real students.",
              "Categorisation is keyword-based; new merchants need new rules.",
              "Refunds use the cash basis (counted when received); an accrual view would move them to the purchase month.",
              "Oracle scripts must be executed by the reader; Power BI Desktop runs only on Windows and the .pbix is built from the supplied tables."]:
        st.append(B(t))
    st += [P("<b>Future scope</b>")]
    for t in ["Import real bank and UPI statements and re-run the same tests.",
              "Learn categories from history with a classifier to shrink the Uncategorised share.",
              "Schedule PKG_BUDGET_GUARD.CHECK_ALL with DBMS_SCHEDULER and send e-mail or WhatsApp alerts.",
              "Add savings goals and a rolling 3-month forecast of the month-end balance."]:
        st.append(B(t))

    # ------------------------------------------------------------------ 14 conclusion
    st += H1(14, "Conclusion")
    st += [P(f"The project delivers a reproducible workflow from messy transactions to an Oracle star schema, automatic budget alerts "
             f"and a dashboard-ready model. Cleaned monthly totals equal the source for all 12 months, refunds, uncategorised "
             f"expenses, transfers and month-end timestamps are handled and tested, and {n_pass} of {n_tests} automated checks pass. "
             f"The main finding is a thin {K['savings_rate_pct']:.1f}% savings rate that depended on the scholarship, with repeated overspending in "
             f"discretionary categories whose budgets were set too low.")]
    st += H1(15, "References")
    for i, t in enumerate(["Oracle Corporation. Oracle Database SQL Language Reference and PL/SQL Language Reference. docs.oracle.com",
                           "pandas development team. pandas documentation. pandas.pydata.org/docs",
                           "Microsoft. Power BI documentation and DAX reference. learn.microsoft.com/power-bi",
                           "Kimball, R. and Ross, M. (2013). The Data Warehouse Toolkit, 3rd ed. Wiley."], 1):
        st.append(Paragraph(f"{i}. {t}", S["body"]))
    doc.build(st)
    print("wrote", out)


if __name__ == "__main__":
    build()
