#!/usr/bin/env python3
"""KPIs, charts and Power BI input tables for the student expense tracker."""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import *  # noqa: F403
from budget_engine import budget_status

BG, INK = "#FFF8F0", "#2E2A3B"
CORAL, AMBER, TEAL, PLUM, SKY, GREY = "#FF6B5B", "#FFB547", "#2BB3A3", "#7B5EA7", "#4C9BE8", "#B8B2C4"
plt.rcParams.update({"figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
                     "axes.edgecolor": INK, "axes.labelcolor": INK, "text.color": INK,
                     "xtick.color": INK, "ytick.color": INK, "font.size": 9,
                     "axes.spines.top": False, "axes.spines.right": False})
MLAB = ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun"]
MKEYS = [f"{y}-{m:02d}" for (y, m) in MONTHS]


def load():
    tx = pd.read_csv(DATA_CLEAN / "transactions_clean.csv", keep_default_na=False)
    tx["ts"] = pd.to_datetime(tx["txn_ts"])
    tx["month"] = tx["ts"].dt.strftime("%Y-%m")
    tx["net_spend"] = np.where(tx.txn_type == "EXPENSE", tx.amount, np.where(tx.txn_type == "REFUND", -tx.amount, 0.0))
    tx["balance_effect"] = np.where(tx.direction == "CR", tx.amount, -tx.amount)
    return tx


def monthly(tx):
    g = tx.groupby("month")
    inc = tx[tx.txn_type == "INCOME"].groupby("month")["amount"].sum()
    gx = tx[tx.txn_type == "EXPENSE"].groupby("month")["amount"].sum()
    rf = tx[tx.txn_type == "REFUND"].groupby("month")["amount"].sum()
    d = pd.DataFrame({"income": inc, "gross_expense": gx, "refunds": rf}).reindex(MKEYS).fillna(0.0)
    d["net_expense"] = d.gross_expense - d.refunds
    d["net_savings"] = d.income - d.net_expense
    d["savings_rate_pct"] = d.net_savings / d.income * 100
    return d.round(2)


def kpis(tx, mo, bs):
    inc = tx[tx.txn_type == "INCOME"]
    ex = tx[tx.txn_type == "EXPENSE"]
    rf = tx[tx.txn_type == "REFUND"]
    total_inc, gross, ref = inc.amount.sum(), ex.amount.sum(), rf.amount.sum()
    net = gross - ref
    cat_net = tx[tx.txn_type.isin(["EXPENSE", "REFUND"])].groupby("category")["net_spend"].sum().sort_values(ascending=False)
    inc_by = inc.groupby("category")["amount"].sum()
    wk = ex.assign(dow=ex.ts.dt.dayofweek)
    ndays = pd.Series(pd.date_range(PERIOD_START, PERIOD_END - pd.Timedelta(days=1))).dt.dayofweek.value_counts()
    wk_avg = (wk.groupby("dow")["amount"].sum() / ndays).round(2)
    fixed = cat_net.reindex(["Room Rent", "Mess & Tiffin", "Mobile & Data", "Subscriptions"]).sum()
    delivery = ex[ex.payee.isin(["Swiggy", "Zomato", "Dominos"])].amount.sum()
    br = bs[bs.status == "BREACH"].groupby("category").size().sort_values(ascending=False)
    wl = tx.groupby("wallet")["balance_effect"].sum() + pd.Series({w: b for w, _, b in WALLETS})
    over = bs[bs.status == "BREACH"].assign(over=lambda d: d.net_spend - d.budget_amount)
    k = dict(
        period="1 Jul 2025 - 30 Jun 2026",
        transactions=len(tx), total_income=round(total_inc, 2), gross_expense=round(gross, 2),
        refunds_amount=round(ref, 2), refunds_count=int(len(rf)), refund_rate_pct=round(ref / gross * 100, 2),
        net_expense=round(net, 2), net_savings=round(total_inc - net, 2),
        savings_rate_pct=round((total_inc - net) / total_inc * 100, 2),
        avg_monthly_net_expense=round(net / 12, 2), avg_monthly_income=round(total_inc / 12, 2),
        months_negative_savings=int((mo.net_savings < 0).sum()),
        highest_month=[MLAB[int(mo.net_expense.values.argmax())], float(mo.net_expense.max())],
        lowest_month=[MLAB[int(mo.net_expense.values.argmin())], float(mo.net_expense.min())],
        allowance_total=round(inc_by.get("Allowance", 0), 2), tutoring_total=round(inc_by.get("Tutoring Income", 0), 2),
        scholarship_total=round(inc_by.get("Scholarship", 0), 2), other_income_total=round(inc_by.get("Other Income", 0), 2),
        self_earned_share_pct=round((total_inc - inc_by.get("Allowance", 0)) / total_inc * 100, 2),
        allowance_coverage_pct=round(inc_by.get("Allowance", 0) / net * 100, 2),
        category_net={k_: round(v, 2) for k_, v in cat_net.items()},
        top_category=[cat_net.index[0], round(cat_net.iloc[0] / net * 100, 2)],
        fixed_cost_share_pct=round(fixed / net * 100, 2),
        uncategorised_amount=round(cat_net.get(UNCAT, 0), 2), uncategorised_share_pct=round(cat_net.get(UNCAT, 0) / net * 100, 2),
        food_delivery_total=round(delivery, 2),
        budgets_total=len(bs), budgets_breach=int((bs.status == "BREACH").sum()),
        budgets_warning=int((bs.status == "WARNING").sum()), budgets_ok=int((bs.status == "OK").sum()),
        breach_by_category=br.to_dict(), total_budget=round(bs.budget_amount.sum(), 2),
        total_budgeted_spend=round(bs.net_spend.sum(), 2),
        worst_overrun=[over.sort_values("over", ascending=False).iloc[0][["month", "category"]].tolist(),
                       round(float(over.over.max()), 2)] if len(over) else None,
        weekday_avg_spend={["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][i]: float(v) for i, v in wk_avg.items()},
        mode_share_pct=(ex.groupby("mode")["amount"].sum() / gross * 100).round(2).sort_values(ascending=False).to_dict(),
        closing_balances={k_: round(v, 2) for k_, v in wl.items()},
        total_closing_balance=round(wl.sum(), 2),
        month_end_rows=int(((tx.ts.dt.day == tx.ts.dt.days_in_month) & (tx.ts.dt.hour == 23) & (tx.ts.dt.minute == 59)).sum()),
    )
    return k


def savefig(name):
    plt.tight_layout()
    plt.savefig(CHARTS / name, dpi=170)
    plt.close()


def charts(tx, mo, bs, k):
    CHARTS.mkdir(parents=True, exist_ok=True)
    # 1 trend ------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(6.4, 3.1))
    x = np.arange(12)
    ax.bar(x, mo.net_savings, color=[TEAL if v >= 0 else CORAL for v in mo.net_savings], alpha=.35, label="Net savings")
    ax.plot(x, mo.income, color=PLUM, marker="o", lw=2, label="Income")
    ax.plot(x, mo.net_expense, color=CORAL, marker="o", lw=2, label="Net expense")
    ax.axhline(0, color=INK, lw=.6)
    ax.set_xticks(x, MLAB); ax.set_ylabel("INR")
    ax.yaxis.set_major_formatter(lambda v, p: f"{v/1000:.0f}k")
    ax.legend(frameon=False, ncol=3, loc="upper left", fontsize=8)
    ax.set_title("Monthly income vs net expense, Jul 2025 - Jun 2026", loc="left", fontweight="bold")
    savefig("c1_trend.png")
    # 2 pie ----------------------------------------------------------------------
    cn = pd.Series(k["category_net"])
    big = cn[cn / cn.sum() >= 0.03]
    pie = pd.concat([big, pd.Series({"Other (small)": cn[cn / cn.sum() < 0.03].sum()})])
    cols = [CORAL, AMBER, TEAL, PLUM, SKY, "#E86AA6", "#8BC34A", "#FF9F68", "#5C6BC0", "#26A69A", GREY, "#9E9E9E"]
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    w, _ = ax.pie(pie.values, colors=cols[:len(pie)], startangle=90, counterclock=False,
                  wedgeprops=dict(width=.42, edgecolor=BG, linewidth=1.5))
    ax.legend(w, [f"{n}  {v/pie.sum()*100:.1f}%" for n, v in pie.items()], loc="center left",
              bbox_to_anchor=(1, .5), frameon=False, fontsize=8)
    ax.text(0, 0, f"INR\n{pie.sum():,.0f}", ha="center", va="center", fontweight="bold")
    ax.set_title("Where the money went: net spend by category", loc="left", fontweight="bold")
    savefig("c2_category_pie.png")
    # 3 heatmap ------------------------------------------------------------------
    piv = bs.pivot(index="category", columns="month", values="utilisation_pct")[MKEYS].reindex(BUDGETED)
    fig, ax = plt.subplots(figsize=(6.6, 3.9))
    from matplotlib.colors import LinearSegmentedColormap
    cm = LinearSegmentedColormap.from_list("u", ["#E6F5F3", "#FFF1CC", AMBER, CORAL, "#B23A48"])
    im = ax.imshow(piv.clip(0, 200).values, cmap=cm, vmin=0, vmax=200, aspect="auto")
    ax.set_xticks(range(12), MLAB); ax.set_yticks(range(len(piv)), piv.index, fontsize=7.5)
    for i in range(piv.shape[0]):
        for j in range(piv.shape[1]):
            v = piv.values[i, j]
            ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=6.2,
                    fontweight="bold" if v > 100 else "normal")
    ax.set_title("Budget utilisation % (bold = breach, above 100)", loc="left", fontweight="bold")
    for s in ax.spines.values(): s.set_visible(False)
    savefig("c3_budget_heatmap.png")
    # 4 breaches by category ----------------------------------------------------------
    st = bs.groupby(["category", "status"]).size().unstack(fill_value=0).reindex(BUDGETED).fillna(0)
    st = st.reindex(columns=["BREACH", "WARNING", "OK"], fill_value=0).sort_values(["BREACH", "WARNING"])
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    left = np.zeros(len(st))
    for col, c in zip(["BREACH", "WARNING", "OK"], [CORAL, AMBER, "#CFE9E5"]):
        ax.barh(st.index, st[col], left=left, color=c, label=col.title(), edgecolor=BG)
        left += st[col].values
    ax.legend(frameon=False, ncol=3, loc="lower right", fontsize=8)
    ax.set_xlabel("months (out of 12)"); ax.tick_params(axis="y", labelsize=7.5)
    ax.set_title("Budget status by category (12 months each)", loc="left", fontweight="bold")
    savefig("c4_breaches.png")
    # 5 weekday -----------------------------------------------------------------------
    wd = pd.Series(k["weekday_avg_spend"])
    fig, ax = plt.subplots(figsize=(3.2, 2.7))
    ax.bar(wd.index, wd.values, color=[CORAL if i >= 5 else PLUM for i in range(7)])
    ax.set_ylabel("avg INR per day"); ax.set_title("Average spend by weekday", loc="left", fontweight="bold", fontsize=9)
    savefig("c5_weekday.png")
    # 6 payment mode ------------------------------------------------------------------------
    ms = pd.Series(k["mode_share_pct"]).sort_values()
    fig, ax = plt.subplots(figsize=(3.2, 2.7))
    ax.barh(ms.index, ms.values, color=TEAL)
    for i, v in enumerate(ms.values): ax.text(v + .5, i, f"{v:.1f}%", va="center", fontsize=7.5)
    ax.set_title("Share of expense value by mode", loc="left", fontweight="bold", fontsize=9)
    ax.set_xlim(0, ms.max() * 1.2)
    savefig("c6_mode.png")


def powerbi_export(tx, bs, mo):
    d = DATA_CLEAN
    out = ROOT / "powerbi" / "data"
    out.mkdir(parents=True, exist_ok=True)
    wal = pd.read_csv(d / "dim_wallet.csv"); cat = pd.read_csv(d / "dim_category.csv")
    mod = pd.read_csv(d / "dim_pay_mode.csv")
    f = tx.merge(wal[["wallet_id", "wallet_name"]], left_on="wallet", right_on="wallet_name") \
          .merge(cat[["category_id", "category_name"]], left_on="category", right_on="category_name") \
          .merge(mod, left_on="mode", right_on="mode_name")
    f = f[["txn_id", "txn_ts", "date_key", "wallet_id", "category_id", "mode_id", "txn_type", "direction",
           "amount", "net_spend", "balance_effect", "payee", "note", "category_source", "ref_txn_id",
           "transfer_ref", "sign_fixed", "is_orphan_refund"]]
    f.to_csv(out / "fact_txn.csv", index=False)
    for n in ["dim_wallet", "dim_category", "dim_pay_mode", "dim_calendar", "budgets_clean"]:
        pd.read_csv(d / f"{n}.csv").to_csv(out / f"{n}.csv", index=False)
    b = bs.merge(cat[["category_id", "category_name"]], left_on="category", right_on="category_name")
    b["budget_month"] = b["month"] + "-01"
    b["budget_date_key"] = b["month"].str.replace("-", "") + "01"
    b[["category_id", "budget_month", "budget_date_key", "budget_amount", "net_spend", "utilisation_pct", "status"]].to_csv(
        out / "budget_status.csv", index=False)
    mo.reset_index(names="month").to_csv(out / "monthly_summary.csv", index=False)


def main():
    tx = load()
    mo = monthly(tx)
    bs = budget_status()
    k = kpis(tx, mo, bs)
    REPORTS.mkdir(exist_ok=True)
    json.dump(k, open(REPORTS / "kpis.json", "w"), indent=2, default=float)
    mo.to_csv(REPORTS / "monthly_summary.csv")
    bs.to_csv(REPORTS / "budget_status_expected.csv", index=False)
    charts(tx, mo, bs, k)
    powerbi_export(tx, bs, mo)
    print(json.dumps({x: k[x] for x in ["total_income", "net_expense", "net_savings", "savings_rate_pct",
                                         "budgets_breach", "budgets_warning", "top_category",
                                         "uncategorised_share_pct", "months_negative_savings"]}, indent=1))


if __name__ == "__main__":
    main()
