#!/usr/bin/env python3
"""Clean the raw student transactions, budgets and wallets.

Every rule is logged to reports/data_quality_log.csv. Rows that cannot be
repaired are moved to data/clean/rejected_transactions.csv with a reason,
so   raw rows = clean rows + rejected rows.
"""
import datetime as dt
import difflib
import re
from collections import Counter
from decimal import Decimal, InvalidOperation

import pandas as pd

from common import *  # noqa: F403
from categorise import keyword_category, tag_category

LOG = []


def L(rule, issue, action, n):
    LOG.append(dict(rule_id=rule, issue=issue, action=action, rows_affected=int(n)))


MON = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep",
                                    "oct", "nov", "dec"], start=1)}
RE_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2}):(\d{2})$")
RE_DMY = re.compile(r"^(\d{2})/(\d{2})/(\d{4}) (\d{2}):(\d{2}):(\d{2})$")
RE_DMON = re.compile(r"^(\d{1,2}) ([A-Za-z]{3}) (\d{4}) (\d{2}):(\d{2}):(\d{2})$")


def parse_ts(s):
    """Return (datetime|None, format_name). Format is decided by pattern, never guessed."""
    s = s.strip()
    try:
        m = RE_ISO.match(s)
        if m:
            y, mo, d, h, mi, se = map(int, m.groups())
            return dt.datetime(y, mo, d, h, mi, se), "iso"
        m = RE_DMY.match(s)
        if m:
            d, mo, y, h, mi, se = map(int, m.groups())
            return dt.datetime(y, mo, d, h, mi, se), "dmy"
        m = RE_DMON.match(s)
        if m:
            d, mon, y, h, mi, se = m.groups()
            return dt.datetime(int(y), MON[mon.lower()], int(d), int(h), int(mi), int(se)), "dmon"
    except (ValueError, KeyError):
        return None, "impossible"
    return None, "unreadable"


MISSING = {"", "n/a", "na", "null", "-", "none", "nan"}


def parse_amount(s):
    """Return (Decimal|None, status). status: ok | missing | bad."""
    t = (s or "").strip()
    if t.lower() in MISSING:
        return None, "missing"
    neg = t.startswith("-")
    t = t.lstrip("-").replace("\u20b9", "").replace(",", "").strip()
    t = re.sub(r"^rs\.?\s*", "", t, flags=re.I).strip()
    try:
        v = Decimal(t)
    except InvalidOperation:
        return None, "bad"
    return (-v if neg else v), "ok"


def clean_transactions():
    raw = pd.read_csv(DATA_RAW / "raw_transactions.csv", dtype=str, keep_default_na=False)
    raw.insert(0, "src_row", raw.index + 2)               # line number in the CSV file
    n_raw = len(raw)
    text_cols = [c for c in raw.columns if c != "src_row"]

    # R01 whitespace -------------------------------------------------------------
    before = raw[text_cols].copy()
    for c in text_cols:
        raw[c] = raw[c].str.replace(r"\s+", " ", regex=True).str.strip()
    L("R01", "Leading/trailing/double spaces", "Trim and collapse spaces",
      (before != raw[text_cols]).any(axis=1).sum())

    raw["reject_reason"] = ""

    def reject(mask, reason):
        mask = mask & (raw["reject_reason"] == "")
        raw.loc[mask, "reject_reason"] = reason
        return int(mask.sum())

    # R02 exact duplicates / conflicting ids -------------------------------------
    dup = raw.duplicated(subset=text_cols, keep="first")
    L("R02", "Exact duplicate rows", "Keep first copy, reject the rest", reject(dup, "DUPLICATE_ROW"))
    idc = raw.duplicated(subset=["txn_id"], keep="first")
    L("R03", "Same txn_id with different content", "Keep first, reject the rest",
      reject(idc, "DUPLICATE_ID_CONFLICT"))

    # R04 test entries -----------------------------------------------------------
    is_test = (raw["payee"] + " " + raw["note"]).str.contains(r"\b(?:test|dummy)\b", case=False, regex=True)
    L("R04", "Test / dummy entries", "Reject", reject(is_test, "TEST_ENTRY"))

    # R05/R06/R07 dates ----------------------------------------------------------
    parsed = raw["txn_ts"].map(parse_ts)
    raw["ts"] = [p[0] for p in parsed]
    raw["fmt"] = [p[1] for p in parsed]
    bad = raw["ts"].isna()
    live = raw["reject_reason"] == ""
    fm = Counter(raw.loc[live & ~bad, "fmt"])
    L("R05", "Three date formats (ISO, DD/MM/YYYY, DD Mon YYYY)",
      "Parse each by its pattern (no guessing)", fm["dmy"] + fm["dmon"])
    L("R06", "Impossible or unreadable dates (31 Apr, 30 Feb, month 13, text)", "Reject",
      reject(bad, "BAD_DATE"))
    out = raw["ts"].notna() & ((raw["ts"] < PERIOD_START) | (raw["ts"] >= PERIOD_END))
    L("R07", "Dates outside 1 Jul 2025 <= ts < 1 Jul 2026", "Reject (half-open window)",
      reject(out, "OUTSIDE_PERIOD"))

    # R08..R11 amounts -----------------------------------------------------------
    am = raw["amount"].map(parse_amount)
    raw["amt"] = [a[0] for a in am]
    raw["amt_status"] = [a[1] for a in am]
    live = raw["reject_reason"] == ""
    L("R08", "Amounts typed as 'Rs. 450', '\u20b91,250.00' or '1,250'", "Strip symbols and commas",
      (live & (raw["amount"].str.contains(r"[\u20b9,]|Rs", regex=True))).sum())
    L("R09", "Missing amount ('', ' ', N/A)", "Reject",
      reject(raw["amt_status"] == "missing", "MISSING_AMOUNT"))
    L("R10", "Unreadable amount", "Reject", reject(raw["amt_status"] == "bad", "BAD_AMOUNT"))
    zero = raw["amt"].map(lambda v: v is not None and v == 0)
    L("R11", "Zero amount", "Reject", reject(zero, "ZERO_AMOUNT"))

    # keep the survivors -----------------------------------------------------------
    rej = raw[raw["reject_reason"] != ""].copy()
    k = raw[raw["reject_reason"] == ""].copy()

    # R12 type + sign ------------------------------------------------------------
    k["txn_type"] = k["txn_type"].str.upper()
    badtype = ~k["txn_type"].isin(TXN_TYPES)
    if badtype.any():
        r2 = k[badtype].copy(); r2["reject_reason"] = "BAD_TYPE"
        rej = pd.concat([rej, r2]); k = k[~badtype]
    L("R12", "Mixed-case transaction type (expense / Expense)", "Upper-case",
      (raw.loc[k.index, "txn_type"] != k["txn_type"]).sum())
    neg = k["amt"].map(lambda v: v < 0)
    k["sign_fixed"] = neg.map({True: "Y", False: "N"})
    k["amt"] = k["amt"].map(abs)
    L("R13", "Negative amount typed for an expense", "Store absolute value, flag sign_fixed = Y", neg.sum())

    # R14 wallet + mode ----------------------------------------------------------
    k["wallet"] = k["wallet"].str.lower().map(WALLET_ALIASES)
    L("R14", "Wallet spelled differently (bank a/c, UPI, ...)", "Map to canonical wallet name",
      (raw.loc[k.index, "wallet"] != k["wallet"]).sum())
    orig_mode = k["pay_mode"].copy()
    k["mode"] = k["pay_mode"].str.lower().map(MODE_ALIASES).fillna("Unknown")
    blank = (orig_mode == "")
    L("R15", "Payment mode spelled differently (GPay, NEFT, DC, ...)", "Map to canonical mode",
      ((orig_mode != k["mode"]) & ~blank).sum())
    L("R16", "Missing payment mode", "Fill with 'Unknown' (the money still moved)", blank.sum())

    # R17 merchant spelling -------------------------------------------------------
    key = k["payee"].str.lower()
    cnt = key.value_counts()
    spell = {}
    for kk, g in k.groupby(key)["payee"]:
        c = g.value_counts()
        mixed = [s for s in c.index if s != s.upper() and s != s.lower()]
        best = (mixed or list(c.index))[0]
        # a merchant seen only in ALL CAPS / all lower case: restore normal capitalisation
        spell[kk] = best.title() if not mixed else best
    anchors = [x for x, v in cnt.items() if v >= 3]
    fix = {}
    for kk, v in cnt.items():
        if v <= 2 and len(kk) >= 6:
            m = difflib.get_close_matches(kk, anchors, n=1, cutoff=0.88)
            if m:
                fix[kk] = m[0]
    canon_key = key.map(lambda x: fix.get(x, x))
    k["payee_clean"] = canon_key.map(spell)
    L("R17", "Merchant case / typo variants (SWIGGY, Swigy)",
      "Lower-case match, then fuzzy match (>= 0.88) to a frequent spelling",
      (k["payee_clean"] != raw.loc[k.index, "payee"]).sum())

    # categorisation ---------------------------------------------------------------
    k = k.sort_values(["ts", "txn_id"]).reset_index(drop=True)
    cat, src = [], []
    for r in k.itertuples():
        if r.txn_type in ("TRANSFER_OUT", "TRANSFER_IN"):
            cat.append(TRANSFER_CAT); src.append("SYSTEM"); continue
        t = tag_category(r.category_tag, r.txn_type if r.txn_type != "REFUND" else "EXPENSE")
        if t:
            cat.append(t); src.append("TAGGED"); continue
        kw = keyword_category(r.payee_clean, r.note, "INCOME" if r.txn_type == "INCOME" else "EXPENSE")
        if kw:
            cat.append(kw); src.append("KEYWORD"); continue
        cat.append("Other Income" if r.txn_type == "INCOME" else UNCAT); src.append("DEFAULT")
    k["category"], k["category_source"] = cat, src

    # refunds inherit the category of the purchase they reverse ---------------------
    ids = dict(zip(k["txn_id"], k.index))
    orphan, linked, check_fail = [], 0, 0
    k["is_orphan_refund"] = "N"
    k["ref_clean"] = ""
    for i, r in k[k["txn_type"] == "REFUND"].iterrows():
        j = ids.get(r["ref_txn_id"]) if r["ref_txn_id"] else None
        if j is not None and k.at[j, "txn_type"] == "EXPENSE":
            k.at[i, "category"] = k.at[j, "category"]
            k.at[i, "category_source"] = "REFUND_LINK"
            k.at[i, "ref_clean"] = r["ref_txn_id"]
            linked += 1
            if r["amt"] > k.at[j, "amt"] or r["ts"] < k.at[j, "ts"]:
                check_fail += 1
        else:
            k.at[i, "is_orphan_refund"] = "Y"
            orphan.append(r["txn_id"])
    k.attrs["refund_check_fail"] = check_fail
    L("R18", "Refund with a known purchase", "Take the purchase's category; refund reduces net spend in the month received", linked)
    L("R19", "Refund whose purchase is not in the data", "Keep as refund, flag is_orphan_refund = Y, no reference", len(orphan))
    L("R20", "Expense with no recognisable category", "Keep in category 'Uncategorised' (never dropped from totals)",
      ((k["category"] == UNCAT) & (k["txn_type"] == "EXPENSE")).sum())
    L("R21", "Hand-typed category tag (case / alias variants)", "Map to canonical category name",
      (k["category_source"] == "TAGGED").sum())
    L("R22", "Missing category tag", "Assign by whole-word keyword on merchant, then note",
      (k["category_source"] == "KEYWORD").sum())

    # transfers: both legs must exist ------------------------------------------------
    tr = k[k["txn_type"].isin(["TRANSFER_OUT", "TRANSFER_IN"])]
    pair = tr.groupby("transfer_ref")["txn_type"].nunique()
    L("R23", "Transfers between own wallets", "Keep as OUT/IN pairs; excluded from income and expense",
      len(tr))
    k.attrs["unpaired_transfers"] = int((pair < 2).sum())

    # final shape ---------------------------------------------------------------------
    k["direction"] = k["txn_type"].map(lambda t: "DR" if t in DEBIT_TYPES else "CR")
    k["date_key"] = k["ts"].map(lambda d: int(d.strftime("%Y%m%d")))
    final = pd.DataFrame({
        "txn_id": k["txn_id"], "txn_ts": k["ts"].dt.strftime("%Y-%m-%d %H:%M:%S"),
        "date_key": k["date_key"], "wallet": k["wallet"], "mode": k["mode"],
        "txn_type": k["txn_type"], "direction": k["direction"],
        "amount": k["amt"].map(lambda v: f"{v:.2f}"), "payee": k["payee_clean"], "note": k["note"],
        "category": k["category"], "category_source": k["category_source"],
        "ref_txn_id": k["ref_clean"], "transfer_ref": k["transfer_ref"],
        "sign_fixed": k["sign_fixed"], "is_orphan_refund": k["is_orphan_refund"]})
    rej_out = rej[["src_row", "txn_id", "txn_ts", "wallet", "txn_type", "amount", "payee", "note",
                   "reject_reason"]].sort_values("src_row")
    L("R24", "TOTAL", f"raw {n_raw} = clean {len(final)} + rejected {len(rej_out)}", len(rej_out))
    assert n_raw == len(final) + len(rej_out)
    return final, rej_out, n_raw, k.attrs


def clean_budgets():
    raw = pd.read_csv(DATA_RAW / "raw_budgets.csv", dtype=str, keep_default_na=False)
    n = len(raw)

    def pmonth(s):
        s = s.strip()
        if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
            return dt.date(int(s[:4]), int(s[5:7]), 1)
        if re.match(r"^\d{2}/\d{2}/\d{4}$", s):
            return dt.date(int(s[6:]), int(s[3:5]), 1)
        mm, yy = s.split()
        return dt.date(int(yy), MON[mm.lower()], 1)

    orig_cat = raw["category"].copy()
    raw["category"] = raw["category"].str.strip().str.lower().map(CATEGORY_ALIASES)
    n_cat_fixed = int((orig_cat != raw["category"]).sum())
    raw["month"] = raw["month"].map(pmonth)
    raw["amt"] = raw["budget_amount"].map(lambda s: parse_amount(s)[0])
    d = raw.duplicated(subset=["category", "month", "amt"], keep="first")
    conflict = raw.duplicated(subset=["category", "month"], keep="first") & ~d
    assert not conflict.any()
    L("B01", "Budget category spelled differently", "Map to canonical name", n_cat_fixed)
    L("B02", "Budget month in three formats / amount with symbols", "Parse to 1st of month, numeric", n)
    L("B03", "Duplicate budget row (same category and month)", "Drop repeat", d.sum())
    out = raw[~d].sort_values(["month", "category"]).reset_index(drop=True)
    assert len(out) == 12 * len(BUDGETED), len(out)
    return pd.DataFrame({"category": out["category"], "budget_month": out["month"].astype(str),
                         "budget_amount": out["amt"].map(lambda v: f"{v:.2f}")}), n, int(d.sum())


def build_dims(tx):
    cats = pd.DataFrame({"category_id": range(1, len(ALL_CATS) + 1), "category_name": ALL_CATS,
                         "category_group": ["EXPENSE"] * 14 + ["EXPENSE"] + ["INCOME"] * 4 + ["TRANSFER"],
                         "is_budgeted": ["Y"] * 14 + ["N"] * 6})
    wal = pd.DataFrame([{"wallet_id": i, "wallet_name": n, "wallet_type": t, "opening_balance": f"{b:.2f}"}
                        for i, (n, t, b) in enumerate(WALLETS, start=1)])
    modes = pd.DataFrame({"mode_id": range(1, len(PAY_MODES) + 1), "mode_name": PAY_MODES})
    days = pd.date_range(PERIOD_START, PERIOD_END - pd.Timedelta(days=1), freq="D")
    cal = pd.DataFrame({
        "date_key": days.strftime("%Y%m%d").astype(int), "cal_date": days.strftime("%Y-%m-%d"),
        "day_name": days.strftime("%A"), "day_of_week": days.dayofweek + 1,
        "is_weekend": ["Y" if d >= 5 else "N" for d in days.dayofweek],
        "week_start": (days - pd.to_timedelta(days.dayofweek, unit="D")).strftime("%Y-%m-%d"),
        "month_no": days.month, "month_name": days.strftime("%B"), "year_month": days.strftime("%Y-%m"),
        "month_start": days.to_period("M").start_time.strftime("%Y-%m-%d"),
        "month_end": days.to_period("M").end_time.normalize().strftime("%Y-%m-%d"),
        "quarter_no": days.quarter,
        "academic_term": ["Odd sem (Jul-Dec)" if d.month >= 7 else "Even sem (Jan-Jun)" for d in days],
        "is_month_end": ["Y" if d.is_month_end else "N" for d in days]})
    return cats, wal, modes, cal


def main():
    DATA_CLEAN.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    tx, rej, n_raw, attrs = clean_transactions()
    bud, nb, nbd = clean_budgets()
    cats, wal, modes, cal = build_dims(tx)
    tx.to_csv(DATA_CLEAN / "transactions_clean.csv", index=False)
    rej.to_csv(DATA_CLEAN / "rejected_transactions.csv", index=False)
    bud.to_csv(DATA_CLEAN / "budgets_clean.csv", index=False)
    cats.to_csv(DATA_CLEAN / "dim_category.csv", index=False)
    wal.to_csv(DATA_CLEAN / "dim_wallet.csv", index=False)
    modes.to_csv(DATA_CLEAN / "dim_pay_mode.csv", index=False)
    cal.to_csv(DATA_CLEAN / "dim_calendar.csv", index=False)
    pd.DataFrame(LOG).to_csv(REPORTS / "data_quality_log.csv", index=False)
    print(f"raw {n_raw} -> clean {len(tx)} + rejected {len(rej)}; budgets {nb} -> {len(bud)}")
    print(rej["reject_reason"].value_counts().to_dict())
    print("refund integrity failures:", attrs["refund_check_fail"], "| unpaired transfers:",
          attrs["unpaired_transfers"])


if __name__ == "__main__":
    main()
