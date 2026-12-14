# Data dictionary

## `data/clean/transactions_clean.csv` -> `FACT_TXN`
| Column | Meaning |
|---|---|
| txn_id | Unique id (TX00001 ...) |
| txn_ts | Timestamp to the second, `YYYY-MM-DD HH:MM:SS` |
| date_key | `YYYYMMDD`, joins to `DIM_CALENDAR` |
| wallet / mode | Bank Account, UPI Wallet, Cash, Canteen Card / UPI, Cash, Debit Card, Net Banking, Canteen Card, Unknown |
| txn_type | INCOME, EXPENSE, REFUND, TRANSFER_OUT, TRANSFER_IN |
| direction | DR for expense and transfer-out, CR otherwise |
| amount | Always positive, 2 decimals |
| payee, note | Cleaned merchant name, free text |
| category, category_source | Final category and how it was decided (TAGGED, KEYWORD, REFUND_LINK, DEFAULT, SYSTEM) |
| ref_txn_id | For a refund: the purchase it reverses |
| transfer_ref | Pairs the OUT and IN legs of one transfer |
| sign_fixed | Y if a negative expense amount was corrected |
| is_orphan_refund | Y if the refund's purchase is not in the data |

## Other tables
`dim_calendar` (365 days, 1 Jul 2025 - 30 Jun 2026), `dim_wallet`, `dim_category` (20), `dim_pay_mode` (6), `budgets_clean.csv` -> `MONTHLY_BUDGET` (168 rows),
`budget_status` (expected PL/SQL result), `monthly_summary`.
