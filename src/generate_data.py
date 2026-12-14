#!/usr/bin/env python3
"""Generate the synthetic student dataset.

Scenario: a B.Tech student living in a rented PG near campus, academic year
1 Jul 2025 - 30 Jun 2026. Income = monthly parental allowance + tuition
income + two scholarship instalments. Four wallets: bank, UPI wallet, cash,
prepaid canteen card.

Outputs
  data/raw/raw_transactions.csv, raw_budgets.csv, raw_wallets.csv   (deliberately dirty)
  data/answer_key/*.csv|json                                       (ground truth for tests)
"""
import calendar
import datetime as dt
import json
import math
import random
from collections import Counter

import numpy as np
import pandas as pd

from common import *  # noqa: F403

SEED = 2026
rnd = random.Random(SEED)
rng = np.random.default_rng(SEED)

EV = []            # truth events
_key = [0]
_tr = [0]


def money(x, lo=10.0):
    x = max(lo, x)
    return round(x) * 1.0 if rnd.random() < 0.7 else round(x, 2)


def ts_in(y, m, day=None, h0=8, h1=22):
    d = day or rnd.randint(1, calendar.monthrange(y, m)[1])
    return dt.datetime(y, m, d, rnd.randint(h0, h1 - 1), rnd.randint(0, 59), rnd.randint(0, 59))


def add(ts, wallet, typ, amount, payee, cat, mode, note="", ref_key=None, tref=None, orphan=False):
    EV.append(dict(key=_key[0], ts=ts, wallet=wallet, type=typ, amount=round(float(amount), 2),
                   payee=payee, note=note, cat=cat, mode=mode, ref_key=ref_key, tref=tref,
                   orphan=orphan))
    _key[0] += 1
    return _key[0] - 1


MODE_WALLET = {"UPI": "UPI Wallet", "Cash": "Cash", "Debit Card": "Bank Account",
               "Net Banking": "Bank Account", "Canteen Card": "Canteen Card"}


def exp(ts, payee, cat, mode, amount, note=""):
    return add(ts, MODE_WALLET[mode], "EXPENSE", amount, payee, cat, mode, note)


def pick(choices):
    """choices: list of (item, weight)."""
    items, w = zip(*choices)
    return rnd.choices(items, weights=w, k=1)[0]


def pois(lam):
    return int(rng.poisson(lam))


# ---------------------------------------------------------------- monthly generation
SEASON = {  # category -> {(y,m): multiplier on event counts}
    "Food Outside": {(2025, 12): 1.2, (2026, 2): 1.3, (2026, 1): 0.85, (2026, 6): 0.8},
    "Entertainment & Outings": {(2026, 2): 1.4, (2025, 10): 1.2},
    "Shopping & Clothing": {(2025, 10): 1.9, (2025, 11): 1.5, (2026, 1): 1.4},
}


def seas(cat, y, m):
    return SEASON.get(cat, {}).get((y, m), 1.0)


UNK_PAYEES = ["Raju Bhaiya", "Shop 14 Sector 62", "Kapoor Traders", "M/s Verma Sons",
              "Sonu Ji", "Gupta Ji Store", "Ravi Anna", "S K Enterprises"]
TUTOR = ["Tuition - Neha", "Tuition - Rohit", "Tuition - Math Coaching", "Tuition - Ayesha"]

for (y, m) in MONTHS:
    last = calendar.monthrange(y, m)[1]
    ym = (y, m)

    # ---- income
    add(dt.datetime(y, m, 1 if m != 7 else 1, 8, rnd.randint(0, 45), rnd.randint(0, 59)),
        "Bank Account", "INCOME", 12000, "Parent Allowance", "Allowance", "Net Banking")
    if ym == (2025, 10):
        add(dt.datetime(y, m, 17, 11, 20, 5), "Bank Account", "INCOME", 2000,
            "Parent Allowance - Festival Bonus", "Allowance", "Net Banking")
    n_tut = {(2025, 11): 2, (2026, 4): 2, (2026, 6): 5}.get(ym, rnd.choice([2, 3, 3, 4]))
    for _ in range(n_tut):
        add(ts_in(y, m, h0=9, h1=21), "UPI Wallet", "INCOME", money(rnd.uniform(800, 1800)),
            rnd.choice(TUTOR), "Tutoring Income", "UPI")
    if ym == (2025, 9):
        add(dt.datetime(2025, 9, 12, 14, 5, 40), "Bank Account", "INCOME", 10000,
            "Merit Scholarship - Instalment 1", "Scholarship", "Net Banking")
    if ym == (2026, 2):
        add(dt.datetime(2026, 2, 18, 15, 12, 9), "Bank Account", "INCOME", 10000,
            "Merit Scholarship - Instalment 2", "Scholarship", "Net Banking")
        add(dt.datetime(2026, 2, 22, 19, 40, 0), "UPI Wallet", "INCOME", 2500,
            "Hackathon Prize - Campus Fest", "Other Income", "UPI")
    if m in (3, 6, 9, 12):   # interest credited at the very end of the quarter
        add(dt.datetime(y, m, last, 23, 59, 0), "Bank Account", "INCOME",
            round(rnd.uniform(48, 92), 2), "Savings Interest", "Other Income", "Net Banking")

    # ---- fixed costs
    if ym == (2025, 10):
        pass   # October rent was paid early, at the very end of September (see below)
    else:
        add(dt.datetime(y, m, 1, 10, rnd.randint(0, 40), rnd.randint(0, 59)),
            "Bank Account", "EXPENSE", 5500, "PG Rent - Mr. Gupta", "Room Rent", "Net Banking")
    if ym == (2025, 9):
        add(dt.datetime(2025, 9, 30, 23, 58, 41), "Bank Account", "EXPENSE", 5500,
            "PG Rent - Mr. Gupta", "Room Rent", "Net Banking", "advance for next month")
    mess = {(2025, 12): 1800, (2026, 6): 1400}.get(ym, 2800)
    add(dt.datetime(y, m, rnd.randint(2, 5), 18, rnd.randint(0, 59), rnd.randint(0, 59)),
        "Bank Account", "EXPENSE", mess, "Annapurna Mess", "Mess & Tiffin", "Net Banking")

    # ---- food outside
    FOOD = [(("Campus Canteen", "Canteen Card", 40, 120), .30), (("Swiggy", "UPI", 180, 420), .20),
            (("Zomato", "UPI", 180, 420), .15), (("Chai Sutta Bar", "Cash", 20, 60), .10),
            (("Momos Corner", "Cash", 60, 140), .10), (("Dominos", "UPI", 250, 500), .08),
            (("Subway", "Debit Card", 180, 320), .07)]
    for _ in range(pois(10 * seas("Food Outside", y, m))):
        (p, md, a, b) = pick(FOOD)
        exp(ts_in(y, m), p, "Food Outside", md, money(rnd.uniform(a, b)),
            rnd.choice(["", "", "", "with friends", "late night", "split bill"]))

    # ---- groceries
    GRO = [(("Blinkit", "UPI", 120, 450), .4), (("Zepto", "UPI", 100, 400), .3),
           (("Local Kirana", "Cash", 40, 200), .3)]
    for _ in range(pois(3.2)):
        (p, md, a, b) = pick(GRO)
        exp(ts_in(y, m), p, "Groceries & Snacks", md, money(rnd.uniform(a, b)))

    # ---- commute
    for _ in range(pois(1.3)):
        exp(ts_in(y, m), "Metro Card Recharge", "Commute", "UPI", rnd.choice([200, 300]))
    for _ in range(pois(1.5)):
        exp(ts_in(y, m), rnd.choice(["Uber", "Ola", "Rapido"]), "Commute", "UPI", money(rnd.uniform(90, 260)))
    for _ in range(pois(3)):
        exp(ts_in(y, m), "Auto Rickshaw", "Commute", "Cash", money(rnd.uniform(30, 120)))

    # ---- books & stationery
    if m in (7, 1):
        exp(ts_in(y, m, h0=11, h1=19), "Pustak Mahal Bookstore", "Books & Stationery", "Debit Card",
            money(rnd.uniform(1400, 2200)), "semester books")
    for _ in range(pois(1.0)):
        exp(ts_in(y, m), rnd.choice(["Sharma Stationers", "Pustak Mahal Bookstore"]),
            "Books & Stationery", rnd.choice(["UPI", "Cash"]), money(rnd.uniform(100, 350)))

    # ---- printing & projects
    for _ in range(pois(3.5 * (1.6 if m in (11, 4) else 1))):
        if rnd.random() < .6:
            exp(ts_in(y, m), "Campus Xerox Shop", "Printing & Projects", "Cash", money(rnd.uniform(20, 150)))
        else:
            exp(ts_in(y, m), "Print Hub", "Printing & Projects", "UPI", money(rnd.uniform(40, 200)))
    if m in (3, 4):
        exp(ts_in(y, m), "Robu Electronics", "Printing & Projects", rnd.choice(["UPI", "Debit Card"]),
            money(rnd.uniform(400, 1100)), "project components")

    # ---- mobile & data
    exp(ts_in(y, m, day=rnd.randint(18, 24)), "Jio Recharge", "Mobile & Data", "UPI", 299)
    if m in (11, 4):
        exp(ts_in(y, m, day=rnd.randint(8, 14)), "Jio Data Booster", "Mobile & Data", "UPI", 49)

    # ---- subscriptions
    exp(ts_in(y, m, day=3, h0=6, h1=9), "Spotify", "Subscriptions", "UPI", 59)
    exp(ts_in(y, m, day=9, h0=6, h1=9), "YouTube Premium", "Subscriptions", "UPI", 79)
    exp(ts_in(y, m, day=15, h0=6, h1=9), "Netflix Share", "Subscriptions", "UPI", 150)
    if m in (9, 1, 5):
        exp(ts_in(y, m, day=22, h0=6, h1=9), "Canva Pro", "Subscriptions", "UPI", 119)

    # ---- entertainment
    for _ in range(pois(1.2 * seas("Entertainment & Outings", y, m))):
        exp(ts_in(y, m, h0=16, h1=23), rnd.choice(["BookMyShow", "PVR Cinemas"]),
            "Entertainment & Outings", "UPI", money(rnd.uniform(250, 480)), "weekend")
    for _ in range(pois(1.0)):
        exp(ts_in(y, m, h0=15, h1=23), "Gaming Cafe", "Entertainment & Outings",
            rnd.choice(["Cash", "UPI"]), money(rnd.uniform(100, 200)))
    if ym in ((2025, 10), (2026, 2), (2026, 3)):
        exp(ts_in(y, m, h0=7, h1=12), "Weekend Trip - Rishikesh" if m != 3 else "Weekend Trip - Jaipur",
            "Entertainment & Outings", "UPI", money(rnd.uniform(800, 1600)), "with friends")
    if ym == (2025, 12):
        exp(ts_in(y, m), "Steam", "Entertainment & Outings", "Debit Card", money(rnd.uniform(450, 650)))

    # ---- shopping
    SHOP = [(("Myntra", "UPI"), .25), (("Amazon", "UPI"), .25), (("Zudio", "Debit Card"), .2),
            (("Decathlon", "Debit Card"), .15), (("Flipkart", "UPI"), .15)]
    for _ in range(pois(1.4 * seas("Shopping & Clothing", y, m))):
        (p, md) = pick(SHOP)
        exp(ts_in(y, m, h0=10, h1=23), p, "Shopping & Clothing", md, money(rnd.uniform(250, 1100)))

    # ---- health
    if rnd.random() < (0.85 if m in (12, 1) else 0.55):
        exp(ts_in(y, m), rnd.choice(["Apollo Pharmacy", "MedPlus"]), "Health & Pharmacy",
            rnd.choice(["UPI", "Cash"]), money(rnd.uniform(90, 380)))
    if rnd.random() < 0.12:
        exp(ts_in(y, m, h0=9, h1=17), "Campus Clinic", "Health & Pharmacy", "Cash", money(rnd.uniform(150, 250)))

    # ---- exams & courses
    if m in (11, 4):
        exp(ts_in(y, m, day=rnd.randint(5, 9), h0=10, h1=16), "University Exam Fee", "Exams & Courses",
            "Net Banking", 1800)
    if ym == (2026, 4):
        exp(ts_in(y, m, day=20, h0=10, h1=16), "NPTEL Exam", "Exams & Courses", "Net Banking", 1000)
    if ym == (2025, 9):
        exp(ts_in(y, m, day=14), "Udemy", "Exams & Courses", "UPI", 449)
    if ym == (2026, 1):
        exp(ts_in(y, m, day=10), "Udemy", "Exams & Courses", "UPI", 549)
    if ym == (2026, 3):
        exp(ts_in(y, m, day=12), "Coursera", "Exams & Courses", "Debit Card", 399)

    # ---- gifts & events
    for _ in range(pois(0.9)):
        exp(ts_in(y, m), rnd.choice(["Birthday Party Contribution", "Gift Shop"]), "Gifts & Events",
            "UPI", money(rnd.uniform(200, 600)))
    if ym == (2025, 8):
        exp(dt.datetime(2025, 8, 9, 12, 10, 30), "Rakhi Gift", "Gifts & Events", "UPI", 450)
    if ym == (2025, 10):
        exp(dt.datetime(2025, 10, 19, 17, 5, 12), "Diwali Gift Hamper", "Gifts & Events", "UPI", 600)
    if ym == (2026, 2):
        exp(ts_in(y, m, day=rnd.randint(10, 14)), "Fest Registration", "Gifts & Events", "UPI",
            money(rnd.uniform(450, 700)))
    if ym == (2026, 6):
        exp(ts_in(y, m, day=20), "Farewell Fund", "Gifts & Events", "UPI", 500)

    # ---- uncategorised (merchant names no keyword rule can recognise)
    for _ in range(pois(2.8)):
        exp(ts_in(y, m), rnd.choice(UNK_PAYEES), UNCAT, rnd.choice(["UPI", "Cash"]),
            money(rnd.uniform(40, 350)))

# ---------------------------------------------------------------- month-end boundary extras
BOUNDARY = [  # (timestamp, payee, category, mode, amount)
    (dt.datetime(2025, 7, 31, 23, 59, 59), "Swiggy", "Food Outside", "UPI", 312.0),
    (dt.datetime(2025, 8, 1, 0, 0, 0), "Auto Rickshaw", "Commute", "Cash", 80.0),
    (dt.datetime(2025, 11, 30, 23, 59, 59), "Dominos", "Food Outside", "UPI", 429.0),
    (dt.datetime(2025, 12, 1, 0, 0, 0), "Rapido", "Commute", "UPI", 135.0),
    (dt.datetime(2026, 1, 31, 23, 59, 59), "BookMyShow", "Entertainment & Outings", "UPI", 350.0),
    (dt.datetime(2026, 2, 1, 0, 0, 0), "Blinkit", "Groceries & Snacks", "UPI", 256.0),
    (dt.datetime(2026, 4, 30, 23, 59, 59), "Zomato", "Food Outside", "UPI", 389.0),
    (dt.datetime(2026, 5, 1, 0, 0, 0), "Campus Xerox Shop", "Printing & Projects", "Cash", 60.0),
    (dt.datetime(2026, 6, 30, 23, 59, 59), "Swiggy", "Food Outside", "UPI", 274.0),
]
for (ts, p, c, md, a) in BOUNDARY:
    exp(ts, p, c, md, a, "month-end")

# ---------------------------------------------------------------- refunds
exp_events = [e for e in EV if e["type"] == "EXPENSE"]
REF_CATS = {"Shopping & Clothing", "Food Outside", "Books & Stationery", "Entertainment & Outings",
            "Exams & Courses", "Groceries & Snacks", "Printing & Projects"}
cands = [e for e in exp_events if e["cat"] in REF_CATS and e["amount"] >= 150
         and e["ts"] < dt.datetime(2026, 6, 24)]
cross = [e for e in cands if (e["ts"] + dt.timedelta(days=3)).month != e["ts"].month
         and e["ts"].day >= calendar.monthrange(e["ts"].year, e["ts"].month)[1] - 2]
rnd.shuffle(cross)
chosen = cross[:5]
rest = [e for e in cands if e not in chosen and e["ts"].day < 24]
rnd.shuffle(rest)
chosen += rest[:15]
# one Udemy refund (Jan purchase refunded in Feb)
udemy = [e for e in exp_events if e["payee"] == "Udemy" and e["ts"].month == 1]
if udemy and udemy[0] not in chosen:
    chosen.append(udemy[0])
for o in chosen:
    full = rnd.random() < 0.7
    amt = o["amount"] if full else round(o["amount"] * rnd.choice([0.4, 0.5, 0.6]), 2)
    if o["payee"] == "Udemy":
        days = 23          # refund lands in the next month
    else:
        days = rnd.randint(1, 5) if o not in cross[:5] else rnd.randint(3, 6)
    ts = (o["ts"] + dt.timedelta(days=days)).replace(hour=11, minute=rnd.randint(0, 59), second=rnd.randint(0, 59))
    add(ts, o["wallet"], "REFUND", amt, "Refund - " + o["payee"], o["cat"], o["mode"],
        rnd.choice(["order cancelled", "item returned", "payment reversed"]), ref_key=o["key"])
# orphan refunds: the original purchase is missing from the data
add(dt.datetime(2025, 11, 14, 11, 15, 0), "UPI Wallet", "REFUND", 180.0, "Refund - Unknown Store",
    UNCAT, "UPI", "payment reversed", orphan=True)
add(dt.datetime(2026, 3, 9, 16, 30, 0), "UPI Wallet", "REFUND", 349.0, "Refund - Unknown Store",
    UNCAT, "UPI", "payment reversed", orphan=True)

# ---------------------------------------------------------------- fund the wallets (top-ups / ATM)
EV.sort(key=lambda e: (e["ts"], e["key"]))
bal = {w: b for (w, _, b) in WALLETS}
SORTED = list(EV)
EV = []
TOP = {"UPI Wallet": ("Wallet Top-up", "Net Banking", "UPI", 1000, 800),
       "Cash": ("ATM Withdrawal", "Debit Card", "Cash", 1000, 300),
       "Canteen Card": ("Canteen Card Recharge", "Net Banking", "Canteen Card", 500, 300)}
emerg = 0


def credit(e):
    return e["type"] in ("INCOME", "REFUND", "TRANSFER_IN")


def bank_cover(ts, need):
    """make sure the bank can pay `need`; otherwise parents send an extra amount."""
    global emerg
    if bal["Bank Account"] < need:
        amt = math.ceil((need - bal["Bank Account"] + 500) / 1000) * 1000
        add(ts - dt.timedelta(minutes=5), "Bank Account", "INCOME", amt, "Parent Allowance - Extra Request",
            "Allowance", "Net Banking", "urgent")
        bal["Bank Account"] += amt
        emerg += 1


for e in SORTED:
    w = e["wallet"]
    if not credit(e) and bal[w] < e["amount"]:
        if w == "Bank Account":
            bank_cover(e["ts"], e["amount"])
        else:
            payee, m_out, m_in, floor_, buf = TOP[w]
            need = e["amount"] - bal[w] + buf
            amt = max(floor_, math.ceil(need / 500) * 500)
            t0 = e["ts"] - dt.timedelta(minutes=1)
            bank_cover(t0, amt)
            _tr[0] += 1
            ref = f"TR{_tr[0]:04d}"
            add(t0, "Bank Account", "TRANSFER_OUT", amt, payee, TRANSFER_CAT, m_out, tref=ref)
            add(t0, w, "TRANSFER_IN", amt, payee, TRANSFER_CAT, m_in, tref=ref)
            bal["Bank Account"] -= amt
            bal[w] += amt
    bal[w] += e["amount"] if credit(e) else -e["amount"]
    EV.append(e)

# keep the original events and drop the throw-away copy of the key counter
EV.sort(key=lambda e: (e["ts"], e["key"], e["type"] != "TRANSFER_OUT"))
# recompute balances straight from the final list for the answer key
final_bal = {w: b for (w, _, b) in WALLETS}
for e in EV:
    final_bal[e["wallet"]] += e["amount"] if credit(e) else -e["amount"]

# ---------------------------------------------------------------- ids and refund links
for i, e in enumerate(EV, start=1):
    e["txn_id"] = f"TX{i:05d}"
by_key = {e["key"]: e for e in EV}
for e in EV:
    e["ref_id"] = by_key[e["ref_key"]]["txn_id"] if e["ref_key"] is not None else ""
    if e["orphan"]:
        e["ref_id"] = "TX99999"      # points to a purchase that does not exist

# ---------------------------------------------------------------- answer key (truth)
truth = pd.DataFrame([{
    "txn_id": e["txn_id"], "ts": e["ts"], "wallet": e["wallet"], "type": e["type"],
    "amount": e["amount"], "category": e["cat"], "mode": e["mode"]} for e in EV])
truth["month"] = truth["ts"].dt.strftime("%Y-%m")
mk = []
for mo, g in truth.groupby("month"):
    inc = g.loc[g.type == "INCOME", "amount"].sum()
    gx = g.loc[g.type == "EXPENSE", "amount"].sum()
    rf = g.loc[g.type == "REFUND", "amount"].sum()
    mk.append(dict(month=mo, income=round(inc, 2), gross_expense=round(gx, 2), refunds=round(rf, 2),
                   net_expense=round(gx - rf, 2), net_savings=round(inc - (gx - rf), 2),
                   txn_count=len(g)))
pd.DataFrame(mk).to_csv(KEY / "monthly_totals.csv", index=False)
cm = truth[truth.type.isin(["EXPENSE", "REFUND"])].copy()
cm["net"] = np.where(cm.type == "EXPENSE", cm.amount, -cm.amount)
(cm.groupby(["month", "category"])["net"].sum().round(2).reset_index()
   .to_csv(KEY / "category_month_net.csv", index=False))
pd.DataFrame([{"wallet": w, "closing_balance": round(v, 2)} for w, v in final_bal.items()]
             ).to_csv(KEY / "closing_balances.csv", index=False)
truth["payee"] = [e["payee"] for e in EV]
truth[["txn_id", "category", "payee", "mode", "type"]].to_csv(KEY / "truth_rows.csv", index=False)

# ---------------------------------------------------------------- build the dirty raw file
payee_count = Counter(e["payee"] for e in EV)
TYPO_OK = {p for p, c in payee_count.items() if c >= 6 and len(p) >= 7 and not p.startswith("Refund")}


def typo(s):
    i = rnd.randint(2, len(s) - 3)
    return s[:i] + s[i + 1:]


def fmt_ts(ts):
    r = rnd.random()
    if r < 0.70:
        return ts.strftime("%Y-%m-%d %H:%M:%S"), "iso"
    if r < 0.90:
        return ts.strftime("%d/%m/%Y %H:%M:%S"), "dmy"
    return ts.strftime("%d %b %Y %H:%M:%S"), "dmon"


def fmt_amt(a):
    r = rnd.random()
    if r < 0.70:
        return (f"{a:.2f}" if a != int(a) else str(int(a)))
    if r < 0.82:
        return f"{a:,.2f}"
    if r < 0.92:
        return f"Rs. {a:,.0f}" if a == int(a) else f"Rs. {a:,.2f}"
    return f"\u20b9{a:,.2f}"


def tag_for(e):
    c = e["cat"]
    if e["type"] in ("TRANSFER_OUT", "TRANSFER_IN"):
        return TRANSFER_CAT if rnd.random() < .5 else ""
    if c == UNCAT or e["orphan"]:
        return ""
    p = 0.6 if e["type"] != "REFUND" else 0.4
    if rnd.random() > p:
        return ""
    r = rnd.random()
    if r < 0.2 and c in TAG_VARIANTS:
        return rnd.choice(TAG_VARIANTS[c])
    if r < 0.35:
        return c.upper()
    if r < 0.45:
        return c.lower()
    return c


counts = Counter()
rows = []
neg_candidates = [e["txn_id"] for e in EV if e["type"] == "EXPENSE" and e["amount"] >= 100]
neg_ids = set(rnd.sample(neg_candidates, 7))
mode_blank = set(rnd.sample([e["txn_id"] for e in EV if e["type"] in ("EXPENSE", "INCOME")], 10))
for e in EV:
    ts_s, kind = fmt_ts(e["ts"])
    counts[f"fmt_{kind}"] += 1
    amt_s = fmt_amt(e["amount"])
    if e["txn_id"] in neg_ids:
        amt_s = "-" + amt_s if not amt_s.startswith("\u20b9") else "-" + amt_s
        counts["negative_amounts"] += 1
    payee = e["payee"]
    if e["type"] not in ("TRANSFER_OUT", "TRANSFER_IN") and rnd.random() < 0.12:
        r = rnd.random()
        if r < 0.35:
            payee = payee.upper()
        elif r < 0.6:
            payee = payee.lower()
        elif r < 0.8:
            payee = " " + payee + "  "
        elif payee in TYPO_OK:
            payee = typo(payee)
    mode = rnd.choice(MODE_VARIANTS[e["mode"]]) if rnd.random() < 0.5 else e["mode"]
    if e["txn_id"] in mode_blank:
        mode = ""
        counts["missing_mode"] += 1
    wallet = rnd.choice(WALLET_VARIANTS[e["wallet"]]) if rnd.random() < 0.3 else e["wallet"]
    typ = e["type"]
    if rnd.random() < 0.2:
        typ = typ.lower() if rnd.random() < .5 else typ.title().replace("_", "_")
    rows.append(dict(txn_id=e["txn_id"], txn_ts=ts_s, wallet=wallet, txn_type=typ, amount=amt_s,
                     payee=payee, note=e["note"], category_tag=tag_for(e), pay_mode=mode,
                     ref_txn_id=e["ref_id"], transfer_ref=e["tref"] or ""))

# junk rows -------------------------------------------------------------------
def junk(i, ts, amt, payee="Swiggy", typ="EXPENSE", mode="UPI", wallet="UPI Wallet", note=""):
    return dict(txn_id=f"TX9{i:04d}", txn_ts=ts, wallet=wallet, txn_type=typ, amount=amt, payee=payee,
                note=note, category_tag="", pay_mode=mode, ref_txn_id="", transfer_ref="")


J = []
J += [junk(1, "2025-09-05 13:10:00", "100", "TEST PAYMENT"),
      junk(2, "2025-12-11 09:30:00", "1", "dummy txn"),
      junk(3, "2026-02-02 21:00:00", "250", "Test Entry - ignore")]
counts["test_entries"] = 3
J += [junk(4, "2025-08-20 12:00:00", ""), junk(5, "2026-01-12 18:20:00", "", "Zomato"),
      junk(6, "2026-03-03 10:10:00", "N/A", "Blinkit"), junk(7, "2026-05-14 20:05:00", " ", "Dominos")]
counts["missing_amounts"] = 4
J += [junk(8, "2025-10-02 12:30:00", "0", "Zomato"), junk(9, "2025-11-19 19:45:00", "0.00", "Swiggy"),
      junk(10, "2026-04-08 08:15:00", "\u20b90", "Metro Card Recharge", mode="UPI")]
counts["zero_amounts"] = 3
J += [junk(11, "2026-04-31 10:00:00", "220", "Zomato"), junk(12, "30/02/2026 12:15:00", "180", "Swiggy"),
      junk(13, "2025-13-05 09:00:00", "95", "Auto Rickshaw", mode="Cash", wallet="Cash"),
      junk(14, "yesterday", "140", "Campus Canteen", mode="Canteen Card", wallet="Canteen Card"),
      junk(15, "31 Sep 2025 08:00:00", "310", "Dominos")]
counts["impossible_dates"] = 5
J += [junk(16, "2025-06-29 20:15:00", "199", "Swiggy"), junk(17, "2025-06-30 23:59:59", "89", "Spotify"),
      junk(18, "2026-07-01 00:00:00", "299", "Jio Recharge"), junk(19, "2026-08-14 10:30:00", "410", "Zomato")]
counts["outside_period"] = 4
dups = rnd.sample(range(len(rows)), 14)
counts["duplicates"] = 14

out = list(rows)
for i in dups:
    out.append(dict(out[i]))
out += J
rnd.shuffle(out)
# keep the file roughly in time order: sort by txn_id (junk ids start with TX9)
out.sort(key=lambda r: (r["txn_id"], rnd.random()))
pd.DataFrame(out).to_csv(DATA_RAW / "raw_transactions.csv", index=False, encoding="utf-8")

# ---------------------------------------------------------------- budgets & wallets
BASE = {"Room Rent": 5500, "Mess & Tiffin": 3000, "Food Outside": 1500, "Groceries & Snacks": 700,
        "Commute": 900, "Books & Stationery": 600, "Printing & Projects": 400, "Mobile & Data": 300,
        "Subscriptions": 300, "Entertainment & Outings": 1000, "Shopping & Clothing": 800,
        "Health & Pharmacy": 300, "Exams & Courses": 500, "Gifts & Events": 400}
OVR = {("Books & Stationery", 7): 2000, ("Books & Stationery", 1): 2000, ("Shopping & Clothing", 10): 1500,
       ("Shopping & Clothing", 11): 1200, ("Mess & Tiffin", 12): 2000, ("Mess & Tiffin", 6): 1500,
       ("Exams & Courses", 11): 2000, ("Exams & Courses", 4): 2800, ("Gifts & Events", 2): 800,
       ("Gifts & Events", 10): 700, ("Entertainment & Outings", 2): 1500, ("Entertainment & Outings", 3): 1500,
       ("Printing & Projects", 4): 800, ("Printing & Projects", 11): 600}
braw = []
for (y, m) in MONTHS:
    for c in EXPENSE_CATS:
        amt = OVR.get((c, m), BASE[c])
        r = rnd.random()
        mon = rnd.choice([f"{y}-{m:02d}-01", f"01/{m:02d}/{y}", dt.date(y, m, 1).strftime("%b %Y")])
        a = rnd.choice([str(amt), f"{amt:,}", f"\u20b9{amt:,}", f"{amt}.00"])
        braw.append(dict(category=c if rnd.random() < .85 else rnd.choice(
            [c.upper(), c.lower(), " " + c + " ", (TAG_VARIANTS.get(c) or [c])[0]]), month=mon, budget_amount=a))
dup_b = rnd.sample(range(len(braw)), 2)
for i in dup_b:
    braw.append(dict(braw[i]))
pd.DataFrame(braw).to_csv(DATA_RAW / "raw_budgets.csv", index=False, encoding="utf-8")
counts["budget_duplicates"] = 2
pd.DataFrame([dict(wallet_name=w, wallet_type=t, opening_balance=f"{b:,.2f}") for (w, t, b) in WALLETS]
             ).to_csv(DATA_RAW / "raw_wallets.csv", index=False, encoding="utf-8")

counts.update({"truth_rows": len(EV), "raw_rows": len(out), "orphan_refunds": 2,
               "refunds": sum(1 for e in EV if e["type"] == "REFUND"),
               "emergency_parent_transfers": emerg})
json.dump(dict(counts), open(KEY / "injection_counts.json", "w"), indent=2)
print("truth rows:", len(EV), "| raw rows:", len(out), "| refunds:", counts["refunds"],
      "| emergency transfers:", emerg)
print("closing balances:", {k: round(v, 2) for k, v in final_bal.items()})
