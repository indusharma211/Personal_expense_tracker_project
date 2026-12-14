# KPI definitions

| KPI | Definition |
|---|---|
| Income | Sum of `INCOME` transactions (allowance, tuition, scholarship, other). Refunds and transfers are not income. |
| Gross expense | Sum of `EXPENSE` transactions. |
| Refunds | Sum of `REFUND` transactions, counted in the month the money is received. |
| Net expense | Gross expense - refunds. |
| Net savings | Income - net expense. |
| Savings rate | Net savings / income. |
| Budget utilisation | Net spend of a category in a month / that month's budget for the category. |
| Budget status | `OK` below 75 %; `WARNING` from 75 % up to and including 100 %; `BREACH` only above 100 %. |
| Allowance coverage | Parental allowance / net expense. |
| Self-earned share | (Income - allowance) / income. |
| Uncategorised share | Net spend in *Uncategorised* / total net expense. |
| Wallet balance | Opening balance + credits - debits (transfers included, because they move money between wallets). |

Month rule: a transaction belongs to the month of its timestamp. Filters are half-open (`>= 1st AND < 1st of next month`), never `BETWEEN 1st AND last day`.
