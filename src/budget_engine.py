"""Python mirror of the PL/SQL budget rule (used to produce the *expected* results
and to test the Oracle package once it has been run).

  utilisation = net spend / budget          (net spend = expenses - refunds)
  BREACH   : net spend  >  budget            (strictly above 100 %)
  WARNING  : net spend >= 75 % of budget and not a breach  (exactly 100 % is a WARNING)
  OK       : below 75 %
All comparisons use integer paise, so there is no floating-point error at the boundaries.
"""
from decimal import Decimal, ROUND_HALF_UP

import pandas as pd

from common import DATA_CLEAN, WARN_PCT


def to_paise(x) -> int:
    return int((Decimal(str(x)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def status_for(spent_paise: int, budget_paise: int) -> str:
    if spent_paise > budget_paise:
        return "BREACH"
    if spent_paise * 100 >= WARN_PCT * budget_paise:
        return "WARNING"
    return "OK"


def pct(spent_paise: int, budget_paise: int) -> Decimal:
    return (Decimal(spent_paise) * 100 / Decimal(budget_paise)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def category_month_net(tx: pd.DataFrame) -> pd.DataFrame:
    e = tx[tx["txn_type"].isin(["EXPENSE", "REFUND"])].copy()
    e["month"] = e["txn_ts"].str[:7]
    e["p"] = e["amount"].astype(str).map(to_paise)
    e["p"] = e["p"].where(e["txn_type"] == "EXPENSE", -e["p"])
    return e.groupby(["month", "category"])["p"].sum().reset_index()


def budget_status(tx=None, bud=None) -> pd.DataFrame:
    tx = tx if tx is not None else pd.read_csv(DATA_CLEAN / "transactions_clean.csv", dtype=str, keep_default_na=False)
    bud = bud if bud is not None else pd.read_csv(DATA_CLEAN / "budgets_clean.csv", dtype=str)
    net = category_month_net(tx)
    b = bud.copy()
    b["month"] = b["budget_month"].str[:7]
    b["budget_p"] = b["budget_amount"].map(to_paise)
    m = b.merge(net, on=["month", "category"], how="left").fillna({"p": 0})
    m["p"] = m["p"].astype(int)
    m["status"] = [status_for(s, bb) for s, bb in zip(m["p"], m["budget_p"])]
    m["utilisation_pct"] = [float(pct(s, bb)) for s, bb in zip(m["p"], m["budget_p"])]
    m["net_spend"] = m["p"] / 100
    m["budget_amount"] = m["budget_p"] / 100
    return m[["month", "category", "budget_amount", "net_spend", "utilisation_pct", "status"]].sort_values(
        ["month", "category"]).reset_index(drop=True)


if __name__ == "__main__":
    s = budget_status()
    print(s["status"].value_counts())
