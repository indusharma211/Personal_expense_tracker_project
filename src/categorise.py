"""Rule-based categorisation: manual tag -> whole-word keywords -> default.

Order matters: 'Metro Card Recharge' must hit Commute before the word
'recharge' could suggest Mobile & Data, so Commute is checked first.
"""
import re

from common import EXPENSE_CATS, INCOME_CATS, UNCAT, CATEGORY_ALIASES

EXPENSE_RULES = [
    ("Room Rent", ["rent", "landlord"]),
    ("Mess & Tiffin", ["mess", "tiffin"]),
    ("Commute", ["metro", "uber", "ola", "rapido", "auto"]),
    ("Mobile & Data", ["jio", "airtel"]),
    ("Food Outside", ["swiggy", "zomato", "canteen", "chai", "momos", "dominos", "subway"]),
    ("Groceries & Snacks", ["blinkit", "zepto", "kirana", "bigbasket"]),
    ("Books & Stationery", ["bookstore", "stationers", "stationery"]),
    ("Printing & Projects", ["xerox", "print", "robu"]),
    ("Subscriptions", ["spotify", "netflix", "youtube", "canva"]),
    ("Entertainment & Outings", ["bookmyshow", "pvr", "gaming", "steam", "trip"]),
    ("Shopping & Clothing", ["myntra", "amazon", "zudio", "decathlon", "flipkart"]),
    ("Health & Pharmacy", ["pharmacy", "medplus", "clinic", "apollo"]),
    ("Exams & Courses", ["exam", "udemy", "coursera", "nptel"]),
    ("Gifts & Events", ["gift", "fest", "birthday", "farewell", "rakhi"]),
]
INCOME_RULES = [
    ("Allowance", ["allowance"]),
    ("Tutoring Income", ["tuition"]),
    ("Scholarship", ["scholarship"]),
    ("Other Income", ["interest", "prize", "cashback"]),
]


def tokens(text: str):
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def keyword_category(payee: str, note: str, txn_type: str):
    """Return a category from whole-word keywords, or None."""
    rules = INCOME_RULES if txn_type == "INCOME" else EXPENSE_RULES
    for text in (payee, note):          # merchant name first, then the free-text note
        tk = tokens(text)
        for cat, words in rules:
            if tk.intersection(words):
                return cat
    return None


def tag_category(tag: str, txn_type: str):
    """Standardise a hand-typed tag; ignore tags that do not fit the transaction type."""
    c = CATEGORY_ALIASES.get((tag or "").strip().lower())
    if c is None:
        return None
    valid = INCOME_CATS if txn_type == "INCOME" else EXPENSE_CATS + [UNCAT]
    return c if c in valid else None
