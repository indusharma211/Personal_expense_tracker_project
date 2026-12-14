#!/usr/bin/env python3
"""Automated checks for the whole pipeline. Writes reports/test_results.csv.

Run:  python tests/run_tests.py        (exit code 1 if any check fails)

The tests need no database. Oracle-side checks are in sql/07_verify.sql and
sql/08_plsql_tests.sql; this suite proves the data and the budget rule, and
checks the generated SQL scripts statically.
"""
import json
import re
import sys
import traceback
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from common import *  # noqa: E402,F403
from budget_engine import budget_status, status_for, to_paise, category_month_net  # noqa: E402

TX = pd.read_csv(DATA_CLEAN / "transactions_clean.csv", dtype=str, keep_default_na=False)
TX["amt"] = TX["amount"].astype(float)
TX["ts"] = pd.to_datetime(TX["txn_ts"])
TX["month"] = TX["ts"].dt.strftime("%Y-%m")
REJ = pd.read_csv(DATA_CLEAN / "rejected_transactions.csv", dtype=str, keep_default_na=False)
RAW = pd.read_csv(DATA_RAW / "raw_transactions.csv", dtype=str, keep_default_na=False)
BUD = pd.read_csv(DATA_CLEAN / "budgets_clean.csv", dtype=str)
INJ = json.load(open(KEY / "injection_counts.json"))
MKEY = pd.read_csv(KEY / "monthly_totals.csv", dtype={"month": str})
CKEY = pd.read_csv(KEY / "category_month_net.csv", dtype={"month": str})
BKEY = pd.read_csv(KEY / "closing_balances.csv")
TRUTH = pd.read_csv(KEY / "truth_rows.csv", dtype=str, keep_default_na=False)
KPI = json.load(open(REPORTS / "kpis.json"))
RESULTS = []


def test(group, name):
    def deco(fn):
        try:
            detail = fn()
            RESULTS.append((group, name, "PASS", detail or ""))
        except AssertionError as e:
            RESULTS.append((group, name, "FAIL", str(e)))
        except Exception as e:  # noqa: BLE001
            RESULTS.append((group, name, "ERROR", "".join(traceback.format_exception_only(type(e), e)).strip()))
        return fn
    return deco


def net(df):
    return df.assign(n=lambda d: d.amt.where(d.txn_type == "EXPENSE", -d.amt.where(d.txn_type == "REFUND", 0)))


# ----------------------------------------------------------------------------- data quality
G = "Data quality"


@test(G, "raw rows = clean rows + rejected rows")
def _():
    assert len(RAW) == len(TX) + len(REJ), (len(RAW), len(TX), len(REJ))
    return f"{len(RAW)} = {len(TX)} + {len(REJ)}"


@test(G, "no duplicate transaction ids in the clean file")
def _():
    assert TX.txn_id.is_unique


@test(G, "every amount is positive and has at most 2 decimals")
def _():
    assert (TX.amt > 0).all()
    assert (TX.amount.str.extract(r"\.(\d+)$")[0].str.len() <= 2).all()


@test(G, "no missing required fields")
def _():
    for c in ["txn_id", "txn_ts", "wallet", "mode", "txn_type", "direction", "amount", "category", "category_source"]:
        assert (TX[c] != "").all(), c


@test(G, "types, directions, wallets, modes and categories are all valid values")
def _():
    assert TX.txn_type.isin(TXN_TYPES).all()
    assert ((TX.txn_type.isin(DEBIT_TYPES)) == (TX.direction == "DR")).all()
    assert TX.wallet.isin([w for w, _, _ in WALLETS]).all()
    assert TX["mode"].isin(PAY_MODES).all()
    assert TX.category.isin(ALL_CATS).all()


@test(G, "every timestamp is inside 1 Jul 2025 <= ts < 1 Jul 2026")
def _():
    assert (TX.ts >= PERIOD_START).all() and (TX.ts < PERIOD_END).all()


@test(G, "every rejected row carries a reason, and only the expected reasons occur")
def _():
    assert (REJ.reject_reason != "").all()
    assert set(REJ.reject_reason) == {"DUPLICATE_ROW", "TEST_ENTRY", "BAD_DATE", "OUTSIDE_PERIOD", "MISSING_AMOUNT", "ZERO_AMOUNT"}


@test(G, "cleaning counts equal the number of defects that were injected")
def _():
    vc = REJ.reject_reason.value_counts().to_dict()
    exp = {"DUPLICATE_ROW": INJ["duplicates"], "TEST_ENTRY": INJ["test_entries"], "BAD_DATE": INJ["impossible_dates"],
           "OUTSIDE_PERIOD": INJ["outside_period"], "MISSING_AMOUNT": INJ["missing_amounts"], "ZERO_AMOUNT": INJ["zero_amounts"]}
    assert vc == exp, (vc, exp)
    assert (TX.sign_fixed == "Y").sum() == INJ["negative_amounts"]
    assert (TX["mode"] == "Unknown").sum() == INJ["missing_mode"]


@test(G, "budgets: 14 categories x 12 months = 168 unique positive rows")
def _():
    assert len(BUD) == 168 and not BUD.duplicated(["category", "budget_month"]).any()
    assert (BUD.budget_amount.astype(float) > 0).all() and BUD.category.nunique() == 14
    assert BUD.budget_month.str.endswith("-01").all()


# ----------------------------------------------------------------------------- edge cases
G = "Edge cases"


@test(G, "month-end rows (23:59:59) and first-of-month rows (00:00:00) land in the correct month")
def _():
    last = TX[(TX.ts.dt.hour == 23) & (TX.ts.dt.minute == 59) & (TX.ts.dt.second == 59)]
    first = TX[(TX.ts.dt.hour == 0) & (TX.ts.dt.minute == 0) & (TX.ts.dt.second == 0)]
    assert len(last) >= 4 and len(first) >= 4, (len(last), len(first))
    assert (last.ts.dt.day == last.ts.dt.days_in_month).all() and (first.ts.dt.day == 1).all()
    ok = MKEY.set_index("month")
    for _, r in last.iterrows():
        assert r.month == r.ts.strftime("%Y-%m")
    return f"{len(last)} last-second rows, {len(first)} first-second rows"


@test(G, "a BETWEEN <1st> AND <last day> filter would lose month-end rows; the half-open filter keeps them")
def _():
    lost = 0
    for (y, m) in MONTHS:
        s = pd.Timestamp(y, m, 1)
        e = s + pd.offsets.MonthBegin(1)
        half = ((TX.ts >= s) & (TX.ts < e)).sum()
        between = ((TX.ts >= s) & (TX.ts <= e - pd.Timedelta(days=1))).sum()
        lost += half - between
    assert lost > 0
    return f"BETWEEN would drop {lost} rows"


@test(G, "rent paid early on 30 Sep counts in September (2 payments) and October has none")
def _():
    r = TX[(TX.category == "Room Rent") & (TX.txn_type == "EXPENSE")].groupby("month").size()
    assert r["2025-09"] == 2 and "2025-10" not in r.index and (r.drop(["2025-09"]) == 1).all()


@test(G, "refunds: purchase known, never above the purchase, never before it; some cross a month")
def _():
    rf = TX[(TX.txn_type == "REFUND") & (TX.is_orphan_refund == "N")]
    p = TX.set_index("txn_id")
    assert (rf.ref_txn_id != "").all() and rf.ref_txn_id.isin(p.index).all()
    pa = rf.ref_txn_id.map(p.amt); pt = rf.ref_txn_id.map(p.ts)
    assert (rf.amt <= pa + 1e-9).all() and (rf.ts >= pt).all()
    assert (rf.category == rf.ref_txn_id.map(p.category)).all()
    tot = rf.groupby("ref_txn_id").amt.sum()
    assert (tot <= tot.index.map(p.amt) + 1e-9).all()
    cross = (rf.month != rf.ref_txn_id.map(p.month)).sum()
    assert cross >= 4
    return f"{len(rf)} linked refunds, {cross} cross a month"


@test(G, "orphan refunds are flagged, kept, and have no reference")
def _():
    o = TX[TX.is_orphan_refund == "Y"]
    assert len(o) == INJ["orphan_refunds"] and (o.ref_txn_id == "").all() and (o.category == UNCAT).all()


@test(G, "uncategorised expense is kept and included in every total")
def _():
    u = TX[(TX.category == UNCAT) & (TX.txn_type == "EXPENSE")]
    assert len(u) > 0 and u.amt.sum() > 0
    assert abs(sum(KPI["category_net"].values()) - KPI["net_expense"]) < 0.01
    assert KPI["category_net"][UNCAT] > 0


@test(G, "transfers come in balanced OUT/IN pairs and are excluded from income and expense")
def _():
    t = TX[TX.txn_type.isin(["TRANSFER_OUT", "TRANSFER_IN"])]
    g = t.groupby("transfer_ref").agg(n=("txn_id", "size"), o=("amt", lambda s: 0))
    assert (g.n == 2).all()
    out = t[t.txn_type == "TRANSFER_OUT"].groupby("transfer_ref").amt.sum()
    inn = t[t.txn_type == "TRANSFER_IN"].groupby("transfer_ref").amt.sum()
    assert ((out - inn).abs() < 1e-9).all()
    assert abs(KPI["total_income"] - TX[TX.txn_type == "INCOME"].amt.sum()) < 0.01


@test(G, "boundary of the date window: 30 Jun 2025 23:59:59 and 1 Jul 2026 00:00:00 are rejected")
def _():
    r = REJ[REJ.reject_reason == "OUTSIDE_PERIOD"].txn_ts
    assert any(x.startswith("2025-06-30 23:59:59") for x in r) and any(x.startswith("2026-07-01 00:00:00") for x in r)


# ----------------------------------------------------------------------------- reconciliation
G = "Reconciliation"
MO = {}
for m, g in TX.groupby("month"):
    inc = g[g.txn_type == "INCOME"].amt.sum(); gx = g[g.txn_type == "EXPENSE"].amt.sum(); rf = g[g.txn_type == "REFUND"].amt.sum()
    MO[m] = dict(income=inc, gross_expense=gx, refunds=rf, net_expense=gx - rf, net_savings=inc - (gx - rf), txn_count=len(g))
for metric in ["income", "gross_expense", "refunds", "net_expense", "net_savings", "txn_count"]:
    def mk(metric=metric):
        def f():
            diffs = [(r.month, round(MO[r.month][metric], 2), r[metric]) for _, r in MKEY.iterrows()
                     if abs(MO[r.month][metric] - r[metric]) > 0.005]
            assert not diffs, diffs
            return "12 months match to the paisa"
        return f
    test(G, f"monthly {metric}: cleaned data = source answer key (12 months)")(mk())


@test(G, "category x month net spend = answer key for every pair")
def _():
    c = TX[TX.txn_type.isin(["EXPENSE", "REFUND"])].assign(n=lambda d: d.amt.where(d.txn_type == "EXPENSE", -d.amt))
    got = c.groupby(["month", "category"]).n.sum().round(2).reset_index().merge(CKEY, on=["month", "category"], how="outer")
    assert len(got) == len(CKEY) and got.n.notna().all() and got.net.notna().all()
    assert ((got.n - got.net).abs() < 0.005).all()
    return f"{len(CKEY)} category-months match"


@test(G, "wallet closing balances = answer key")
def _():
    bal = TX.assign(e=lambda d: d.amt.where(d.direction == "CR", -d.amt)).groupby("wallet").e.sum()
    for (w, _, ob) in WALLETS:
        want = BKEY.set_index("wallet").closing_balance[w]
        assert abs(ob + bal[w] - want) < 0.005, w
    assert all(ob + bal[w] >= -0.005 for (w, _, ob) in WALLETS)


@test(G, "cleaned category = true category for every row (keyword rules recover all blank tags)")
def _():
    m = TX.merge(TRUTH, on="txn_id", suffixes=("", "_t"))
    bad = m[m.category != m.category_t]
    assert len(bad) == 0, bad[["txn_id", "payee", "category", "category_t"]].head().to_string()
    return f"{len(m)} of {len(m)} rows correct ({(TX.category_source == 'KEYWORD').sum()} by keyword)"


@test(G, "merchant normalisation recovers the true merchant name for every row")
def _():
    m = TX.merge(TRUTH, on="txn_id", suffixes=("", "_t"))
    bad = m[m.payee != m.payee_t]
    assert len(bad) == 0, bad[["txn_id", "payee", "payee_t"]].head().to_string()


# ----------------------------------------------------------------------------- budget engine
G = "Budget engine (mirror of PL/SQL)"


@test(G, "status boundaries: 74.999 % OK, 75 % WARNING, 100 % WARNING, 100.001 % BREACH")
def _():
    b = to_paise(1000)
    assert status_for(to_paise(749.99), b) == "OK" and status_for(to_paise(750), b) == "WARNING"
    assert status_for(to_paise(1000), b) == "WARNING" and status_for(to_paise(1000.01), b) == "BREACH"
    assert status_for(to_paise(-50), b) == "OK"


@test(G, "BREACH + WARNING + OK = 168 category-months and match kpis.json")
def _():
    s = budget_status()
    vc = s.status.value_counts()
    assert len(s) == 168 and vc.sum() == 168
    assert vc.get("BREACH", 0) == KPI["budgets_breach"] and vc.get("WARNING", 0) == KPI["budgets_warning"]
    return f"BREACH {vc.get('BREACH',0)}, WARNING {vc.get('WARNING',0)}, OK {vc.get('OK',0)}"


@test(G, "status computed from the answer key (truth) equals status computed from cleaned data")
def _():
    s = budget_status().set_index(["month", "category"]).status
    k = CKEY.set_index(["month", "category"]).net
    b = BUD.assign(month=BUD.budget_month.str[:7]).set_index(["month", "category"]).budget_amount.astype(float)
    for key, bud in b.items():
        spent = float(k.get(key, 0.0))
        assert status_for(to_paise(round(spent, 2)), to_paise(bud)) == s[key], key


@test(G, "a refund can clear a breach (engine scenario)")
def _():
    bud = pd.DataFrame({"category": ["Food Outside"], "budget_month": ["2026-01-01"], "budget_amount": ["1000.00"]})
    base = dict(wallet="UPI Wallet", category="Food Outside")
    tx = pd.DataFrame([dict(base, txn_ts="2026-01-05 10:00:00", txn_type="EXPENSE", amount="1100.00"),
                       dict(base, txn_ts="2026-01-20 10:00:00", txn_type="REFUND", amount="400.00")])
    assert budget_status(tx.iloc[:1], bud).status[0] == "BREACH"
    assert budget_status(tx, bud).status[0] == "OK"            # 700 of 1000 = 70 %


@test(G, "a refund received next month lowers that month, not the purchase month")
def _():
    bud = pd.DataFrame({"category": ["Food Outside"] * 2, "budget_month": ["2026-01-01", "2026-02-01"],
                        "budget_amount": ["1000.00", "1000.00"]})
    base = dict(wallet="UPI Wallet", category="Food Outside")
    tx = pd.DataFrame([dict(base, txn_ts="2026-01-31 23:59:59", txn_type="EXPENSE", amount="1200.00"),
                       dict(base, txn_ts="2026-02-02 10:00:00", txn_type="REFUND", amount="1200.00")])
    s = budget_status(tx, bud).set_index("month")
    assert s.status["2026-01"] == "BREACH" and s.net_spend["2026-02"] == -1200 and s.status["2026-02"] == "OK"


# ----------------------------------------------------------------------------- SQL scripts (static)
G = "SQL scripts (static)"
LOAD = (SQL / "02_load_data.sql").read_text(encoding="utf-8")


@test(G, "all SQL scripts exist")
def _():
    for f in ["01_schema", "02_load_data", "03_views", "04_pkg_budget_guard", "05_trigger", "06_queries",
              "07_verify", "08_plsql_tests"]:
        assert (SQL / f"{f}.sql").exists(), f


@test(G, "load script inserts exactly the clean rows (365 dates, 4 wallets, 20 categories, 6 modes)")
def _():
    n = lambda t: len(re.findall(rf"^INSERT INTO {t}\b", LOAD, flags=re.M))
    assert (n("dim_calendar"), n("dim_wallet"), n("dim_category"), n("dim_pay_mode"), n("fact_txn"),
            n("monthly_budget")) == (365, 4, 20, 6, len(TX), len(BUD)), "row counts differ"


@test(G, "total amount inside the fact INSERTs equals the clean file to the paisa")
def _():
    rows = re.findall(r"'(?:DR|CR)', ([0-9]+\.[0-9]{2}), ", LOAD)
    assert len(rows) == len(TX)
    assert abs(sum(float(x) for x in rows) - TX.amt.sum()) < 0.005


@test(G, "schema has 7 tables, constraints for amount>0, debit/credit, unique budget; trigger is a compound trigger")
def _():
    ddl = (SQL / "01_schema.sql").read_text()
    assert len(re.findall(r"CREATE TABLE", ddl)) == 7
    for needle in ["ck_amount_pos", "ck_type_direction", "uq_budget_cat_month", "GENERATED ALWAYS AS", "fk_txn_ref"]:
        assert needle in ddl, needle
    trg = (SQL / "05_trigger.sql").read_text()
    assert "COMPOUND TRIGGER" in trg and "AFTER STATEMENT" in trg and "AFTER EACH ROW" in trg
    pkg = (SQL / "04_pkg_budget_guard.sql").read_text()
    assert "PACKAGE BODY pkg_budget_guard" in pkg and "c_warn_pct CONSTANT NUMBER := 75" in pkg


@test(G, "PL/SQL test script expects the same breach/warning counts as the Python engine")
def _():
    t = (SQL / "08_plsql_tests.sql").read_text()
    assert f"BREACH count = {KPI['budgets_breach']}" in t and f"WARNING count = {KPI['budgets_warning']}" in t
    assert "@@" not in t


@test(G, "view and package use the same rule (75 % warning, strictly-above-100 % breach)")
def _():
    v = (SQL / "03_views.sql").read_text(); p = (SQL / "04_pkg_budget_guard.sql").read_text()
    assert "* 100 >= 75 * b.budget_amount" in v and "> b.budget_amount" in v
    assert "p_net_spend * 100 >= c_warn_pct * p_budget" in p


# ----------------------------------------------------------------------------- output
df = pd.DataFrame(RESULTS, columns=["group", "test", "result", "detail"])
df.insert(0, "no", range(1, len(df) + 1))
REPORTS.mkdir(exist_ok=True)
df.to_csv(REPORTS / "test_results.csv", index=False)
print(df.groupby("group").result.value_counts().unstack(fill_value=0).to_string())
bad = df[df.result != "PASS"]
for _, r in bad.iterrows():
    print(f"\n{r.result}: [{r.group}] {r.test}\n   {r.detail}")
print(f"\n{(df.result == 'PASS').sum()} of {len(df)} checks passed")
sys.exit(1 if len(bad) else 0)
