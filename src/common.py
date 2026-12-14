"""Shared constants and paths for the CampusPurse student expense tracker."""
from pathlib import Path
import datetime as dt

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_CLEAN = ROOT / "data" / "clean"
KEY = ROOT / "data" / "answer_key"
REPORTS = ROOT / "reports"
CHARTS = REPORTS / "charts"
SQL = ROOT / "sql"

# Academic year 2025-26. The window is half-open: start <= ts < end.
PERIOD_START = dt.datetime(2025, 7, 1, 0, 0, 0)
PERIOD_END = dt.datetime(2026, 7, 1, 0, 0, 0)
MONTHS = [(2025, m) for m in range(7, 13)] + [(2026, m) for m in range(1, 7)]

EXPENSE_CATS = [
    "Room Rent", "Mess & Tiffin", "Food Outside", "Groceries & Snacks", "Commute",
    "Books & Stationery", "Printing & Projects", "Mobile & Data", "Subscriptions",
    "Entertainment & Outings", "Shopping & Clothing", "Health & Pharmacy",
    "Exams & Courses", "Gifts & Events",
]
UNCAT = "Uncategorised"
INCOME_CATS = ["Allowance", "Tutoring Income", "Scholarship", "Other Income"]
TRANSFER_CAT = "Internal Transfer"
BUDGETED = list(EXPENSE_CATS)                       # 14 budgeted categories
ALL_CATS = EXPENSE_CATS + [UNCAT] + INCOME_CATS + [TRANSFER_CAT]   # 20

WALLETS = [  # name, type, opening balance (INR)
    ("Bank Account", "BANK", 9000.00),
    ("UPI Wallet", "WALLET", 1200.00),
    ("Cash", "CASH", 600.00),
    ("Canteen Card", "PREPAID", 400.00),
]
PAY_MODES = ["UPI", "Cash", "Debit Card", "Net Banking", "Canteen Card", "Unknown"]
TXN_TYPES = ["INCOME", "EXPENSE", "REFUND", "TRANSFER_OUT", "TRANSFER_IN"]
DEBIT_TYPES = {"EXPENSE", "TRANSFER_OUT"}

WARN_PCT = 75      # WARNING from 75% of budget (inclusive)
BREACH_PCT = 100   # BREACH only when spend is strictly above budget

MODE_ALIASES = {
    "upi": "UPI", "gpay": "UPI", "google pay": "UPI", "phonepe": "UPI", "paytm": "UPI",
    "cash": "Cash",
    "debit card": "Debit Card", "debit": "Debit Card", "dc": "Debit Card",
    "net banking": "Net Banking", "netbanking": "Net Banking", "neft": "Net Banking", "imps": "Net Banking",
    "canteen card": "Canteen Card", "canteen": "Canteen Card",
    "unknown": "Unknown",
}
MODE_VARIANTS = {   # used by the generator to create messy spellings
    "UPI": ["upi", "UPI", "GPay", "Google Pay", "PhonePe", "Paytm"],
    "Cash": ["cash", "CASH", "Cash"],
    "Debit Card": ["debit card", "Debit", "DC", "Debit Card"],
    "Net Banking": ["Netbanking", "NEFT", "net banking", "IMPS", "Net Banking"],
    "Canteen Card": ["canteen card", "Canteen", "Canteen Card"],
}
WALLET_ALIASES = {
    "bank account": "Bank Account", "bank a/c": "Bank Account", "bank": "Bank Account",
    "upi wallet": "UPI Wallet", "upi": "UPI Wallet",
    "cash": "Cash", "canteen card": "Canteen Card",
}
WALLET_VARIANTS = {
    "Bank Account": ["bank account", "BANK ACCOUNT", "Bank A/c", "Bank Account"],
    "UPI Wallet": ["upi wallet", "UPI", "UPI Wallet"],
    "Cash": ["CASH", "cash", "Cash"],
    "Canteen Card": ["canteen card", "Canteen Card"],
}

# Alternative ways people tag a category by hand (all keys lower-case).
TAG_VARIANTS = {
    "Room Rent": ["rent"], "Mess & Tiffin": ["mess"],
    "Food Outside": ["food out", "eating out"], "Groceries & Snacks": ["groceries", "snacks"],
    "Commute": ["travel", "transport"], "Books & Stationery": ["books", "study material"],
    "Printing & Projects": ["printing", "project"], "Mobile & Data": ["recharge", "mobile"],
    "Subscriptions": ["subscription", "apps"], "Entertainment & Outings": ["entertainment", "outings"],
    "Shopping & Clothing": ["shopping", "clothes"], "Health & Pharmacy": ["health", "medical"],
    "Exams & Courses": ["exam fee", "course"], "Gifts & Events": ["gifts", "events"],
    "Allowance": ["pocket money"], "Tutoring Income": ["tuition", "tutoring"],
    "Scholarship": ["scholarships"], "Other Income": ["other"],
}
CATEGORY_ALIASES = {c.lower(): c for c in ALL_CATS}
for _c, _vs in TAG_VARIANTS.items():
    for _v in _vs:
        CATEGORY_ALIASES[_v] = _c
CATEGORY_ALIASES["uncategorized"] = UNCAT


def month_key(ts) -> str:
    return ts.strftime("%Y-%m")
