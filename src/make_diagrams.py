#!/usr/bin/env python3
"""Architecture and star-schema (ER) diagrams drawn with matplotlib."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from common import CHARTS

BG, INK = "#FFF8F0", "#2E2A3B"
CORAL, AMBER, TEAL, PLUM, SKY = "#FF6B5B", "#FFB547", "#2BB3A3", "#7B5EA7", "#4C9BE8"


def box(ax, x, y, w, h, title, lines, color, fs=7.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.015",
                                fc="white", ec=color, lw=1.6))
    ax.add_patch(FancyBboxPatch((x, y + h - 0.055), w, 0.055, boxstyle="round,pad=0.01,rounding_size=0.015",
                                fc=color, ec=color, lw=1.6))
    ax.text(x + w / 2, y + h - 0.0275, title, ha="center", va="center", color="white", fontsize=fs + .6, fontweight="bold")
    for i, ln in enumerate(lines):
        ax.text(x + 0.012, y + h - 0.09 - i * 0.043, ln, ha="left", va="center", fontsize=fs, color=INK,
                fontweight="bold" if ln.startswith("PK") else "normal")


def arrow(ax, a, b, label=None, style="-|>", color=INK, rad=0.0):
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle=style, color=color, lw=1.2,
                                                       connectionstyle=f"arc3,rad={rad}"))
    if label:
        ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + .015, label, fontsize=6.5, ha="center", color=color)


def architecture():
    fig, ax = plt.subplots(figsize=(8.2, 3.3)); fig.patch.set_facecolor(BG); ax.set_facecolor(BG)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    steps = [("1  Source", ["raw_transactions.csv", "raw_budgets.csv", "raw_wallets.csv", "(synthetic, seed 2026)"], AMBER),
             ("2  Python / pandas", ["clean_data.py (23 rules)", "categorise.py (keywords)", "rejects + quality log", "budget_engine.py"], CORAL),
             ("3  Oracle", ["star schema (7 tables)", "7 SQL views", "PKG_BUDGET_GUARD", "compound trigger"], PLUM),
             ("4  Power BI", ["6 relationships", "date table + DAX", "pie, trend, heatmap", "slicers + drill-down"], TEAL)]
    for i, (t, ls, c) in enumerate(steps):
        x = 0.02 + i * 0.245
        box(ax, x, 0.42, 0.205, 0.42, t, ls, c, fs=7.4)
        if i < 3:
            arrow(ax, (x + 0.205, 0.63), (x + 0.245, 0.63))
    ax.add_patch(FancyBboxPatch((0.02, 0.05), 0.93, 0.15, boxstyle="round,pad=0.01,rounding_size=0.015",
                                fc="#FFF1CC", ec=AMBER, lw=1.4))
    ax.text(0.485, 0.125, "Automated checks at every step: tests/run_tests.py (38 checks) + sql/07_verify.sql + sql/08_plsql_tests.sql",
            ha="center", va="center", fontsize=7.6, fontweight="bold")
    for i in range(4):
        arrow(ax, (0.02 + i * 0.245 + 0.1, 0.42), (0.02 + i * 0.245 + 0.1, 0.20), style="-", color=AMBER)
    fig.savefig(CHARTS / "d1_architecture.png", dpi=190, bbox_inches="tight", facecolor=BG)
    plt.close(fig)


def er():
    fig, ax = plt.subplots(figsize=(8.2, 5.6)); fig.patch.set_facecolor(BG); ax.set_facecolor(BG)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    # fact in the centre
    box(ax, 0.34, 0.02, 0.32, 0.86, "FACT_TXN  (638 rows)", [
        "PK txn_id", "txn_ts  (DATE, to the second)", "FK date_key", "FK wallet_id", "FK category_id", "FK mode_id",
        "txn_type  INCOME|EXPENSE|REFUND|", "          TRANSFER_OUT|TRANSFER_IN", "direction  DR|CR",
        "amount  CHECK > 0", "payee, note", "category_source", "FK ref_txn_id -> txn_id (refund)",
        "transfer_ref, sign_fixed", "is_orphan_refund", "net_spend  (virtual)", "balance_effect  (virtual)"], CORAL, fs=6.6)
    box(ax, 0.02, 0.51, 0.26, 0.37, "DIM_CALENDAR  (365)", ["PK date_key  YYYYMMDD", "cal_date, day_name", "day_of_week, is_weekend",
                                                           "week_start, month_no", "year_month, month_start", "quarter_no, academic_term", "is_month_end"], SKY, fs=6.6)
    box(ax, 0.02, 0.25, 0.26, 0.23, "DIM_WALLET  (4)", ["PK wallet_id", "wallet_name  UNIQUE", "wallet_type", "opening_balance"], SKY, fs=6.6)
    box(ax, 0.02, 0.02, 0.26, 0.19, "DIM_PAY_MODE  (6)", ["PK mode_id", "mode_name  UNIQUE"], SKY, fs=6.6)
    box(ax, 0.72, 0.66, 0.26, 0.22, "DIM_CATEGORY  (20)", ["PK category_id", "category_name  UNIQUE", "category_group", "is_budgeted"], SKY, fs=6.6)
    box(ax, 0.72, 0.33, 0.26, 0.29, "MONTHLY_BUDGET  (168)", ["PK budget_id", "FK category_id", "budget_month  (1st)", "budget_amount > 0", "UNIQUE(category, month)"], TEAL, fs=6.6)
    box(ax, 0.72, 0.01, 0.26, 0.30, "BUDGET_FLAG  (PL/SQL)", ["PK flag_id", "FK budget_id  UNIQUE", "net_spend, utilisation_pct", "flag_level  WARNING|BREACH", "flag_message, flagged_at"], PLUM, fs=6.6)
    arrow(ax, (0.28, 0.70), (0.34, 0.70), style="-")
    arrow(ax, (0.28, 0.36), (0.34, 0.45), style="-")
    arrow(ax, (0.28, 0.11), (0.34, 0.20), style="-")
    arrow(ax, (0.66, 0.77), (0.72, 0.77), style="-")
    arrow(ax, (0.85, 0.66), (0.85, 0.62), style="-", color=TEAL)
    arrow(ax, (0.85, 0.33), (0.85, 0.31), style="-", color=PLUM)
    ax.text(0.5, 0.935, "refund -> purchase (self reference)", ha="center", fontsize=6.5, color=CORAL, style="italic")
    ax.annotate("", xy=(0.58, 0.885), xytext=(0.42, 0.885),
                arrowprops=dict(arrowstyle="-|>", color=CORAL, connectionstyle="arc3,rad=-0.6", lw=1.1))
    ax.text(0.5, 0.995, "Star schema: FACT_TXN in the centre, dimensions around it (PK = primary key, FK = foreign key)",
            ha="center", va="top", fontsize=8, fontweight="bold", color=INK)
    fig.savefig(CHARTS / "d2_er_diagram.png", dpi=190, bbox_inches="tight", facecolor=BG)
    plt.close(fig)


if __name__ == "__main__":
    CHARTS.mkdir(parents=True, exist_ok=True)
    architecture(); er()
    print("diagrams written")
