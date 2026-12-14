# Data-quality report

Source: `data/raw/*.csv` (synthetic, seed 2026). Cleaning script: `src/clean_data.py`. Machine-readable log: `reports/data_quality_log.csv`.

## Row accounting
**671 raw transaction rows = 638 clean rows + 33 rejected rows.** Nothing is dropped silently:
every rejected row is saved in `data/clean/rejected_transactions.csv` with its source line number and a reason.

Budgets: 170 raw rows -> 168 clean rows (14 categories x 12 months, 2 duplicates removed).

## Rules applied
| Rule | Issue | Action | Rows |
|---|---|---|---|
| R01 | Leading/trailing/double spaces | Trim and collapse spaces | 14 |
| R02 | Exact duplicate rows | Keep first copy, reject the rest | 14 |
| R03 | Same txn_id with different content | Keep first, reject the rest | 0 |
| R04 | Test / dummy entries | Reject | 3 |
| R05 | Three date formats (ISO, DD/MM/YYYY, DD Mon YYYY) | Parse each by its pattern (no guessing) | 186 |
| R06 | Impossible or unreadable dates (31 Apr, 30 Feb, month 13, text) | Reject | 5 |
| R07 | Dates outside 1 Jul 2025 <= ts < 1 Jul 2026 | Reject (half-open window) | 4 |
| R08 | Amounts typed as 'Rs. 450', '₹1,250.00' or '1,250' | Strip symbols and commas | 142 |
| R09 | Missing amount ('', ' ', N/A) | Reject | 4 |
| R10 | Unreadable amount | Reject | 0 |
| R11 | Zero amount | Reject | 3 |
| R12 | Mixed-case transaction type (expense / Expense) | Upper-case | 117 |
| R13 | Negative amount typed for an expense | Store absolute value, flag sign_fixed = Y | 7 |
| R14 | Wallet spelled differently (bank a/c, UPI, ...) | Map to canonical wallet name | 120 |
| R15 | Payment mode spelled differently (GPay, NEFT, DC, ...) | Map to canonical mode | 236 |
| R16 | Missing payment mode | Fill with 'Unknown' (the money still moved) | 10 |
| R17 | Merchant case / typo variants (SWIGGY, Swigy) | Lower-case match, then fuzzy match (>= 0.88) to a frequent spelling | 52 |
| R18 | Refund with a known purchase | Take the purchase's category; refund reduces net spend in the month received | 21 |
| R19 | Refund whose purchase is not in the data | Keep as refund, flag is_orphan_refund = Y, no reference | 2 |
| R20 | Expense with no recognisable category | Keep in category 'Uncategorised' (never dropped from totals) | 31 |
| R21 | Hand-typed category tag (case / alias variants) | Map to canonical category name | 300 |
| R22 | Missing category tag | Assign by whole-word keyword on merchant, then note | 210 |
| R23 | Transfers between own wallets | Keep as OUT/IN pairs; excluded from income and expense | 74 |
| B01 | Budget category spelled differently | Map to canonical name | 14 |
| B02 | Budget month in three formats / amount with symbols | Parse to 1st of month, numeric | 170 |
| B03 | Duplicate budget row (same category and month) | Drop repeat | 2 |

## Rejected rows by reason
| Reason | Rows |
|---|---|
| DUPLICATE_ROW | 14 |
| BAD_DATE | 5 |
| MISSING_AMOUNT | 4 |
| OUTSIDE_PERIOD | 4 |
| TEST_ENTRY | 3 |
| ZERO_AMOUNT | 3 |

## Categorisation coverage
| Source of category | Rows |
|---|---|
| TAGGED (hand-typed tag) | 300 |
| KEYWORD (merchant / note) | 210 |
| REFUND_LINK (inherited from purchase) | 21 |
| DEFAULT | 33 |
| SYSTEM (transfers) | 74 |

Uncategorised expense is kept in every total: INR 5,664.89 (2.84% of net spend).

## Reconciliation against the answer key
`data/answer_key/monthly_totals.csv` holds the true monthly totals produced before any defect was injected.
For all 12 months and the metrics income, gross expense, refunds, net expense, net savings and transaction count the cleaned data
matches the key to the paisa, as does every category-month and every wallet balance (`tests/run_tests.py`, group *Reconciliation*).

| Month | Income | Gross expense | Refunds | Net expense | Net savings | Txns |
|---|---|---|---|---|---|---|
| 2025-07 | 14224.0 | 17286.67 | 0.0 | 17286.67 | -3062.67 | 53 |
| 2025-08 | 16890.64 | 16391.75 | 264.4 | 16127.35 | 763.29 | 58 |
| 2025-09 | 28536.88 | 21667.24 | 1506.0 | 20161.24 | 8375.64 | 56 |
| 2025-10 | 16591.51 | 10585.8 | 0.0 | 10585.8 | 6005.71 | 44 |
| 2025-11 | 14973.0 | 19886.39 | 2750.0 | 17136.39 | -2163.39 | 61 |
| 2025-12 | 16117.16 | 15501.47 | 171.6 | 15329.87 | 787.29 | 55 |
| 2026-01 | 15647.0 | 20481.37 | 0.0 | 20481.37 | -4834.37 | 51 |
| 2026-02 | 28389.0 | 19720.62 | 759.65 | 18960.97 | 9428.03 | 61 |
| 2026-03 | 16987.21 | 18152.61 | 1283.0 | 16869.61 | 117.6 | 53 |
| 2026-04 | 14268.0 | 20990.1 | 633.7 | 20356.4 | -6088.4 | 64 |
| 2026-05 | 15041.92 | 15494.8 | 0.0 | 15494.8 | -452.88 | 51 |
| 2026-06 | 18921.54 | 11902.62 | 1048.0 | 10854.62 | 8066.92 | 31 |

