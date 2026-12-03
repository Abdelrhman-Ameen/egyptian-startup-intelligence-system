# Cash-flow simulation

FinChat compares the cash impact of decisions using a financial file or figures typed in the chat. With an attachment, Python uses the file as the baseline and applies only the requested changes to a copy of that baseline.

## Try it locally

1. Start FinChat using the [RAG setup](../rag_chat/README.md).
2. Ask “لو قللت التسويق ٨ آلاف جنيه كل شهر، الكاش هيفرق كام؟” The chat can calculate the change from the amount alone.
3. Ask “لو خفضت التسويق ٢٠٪، الكاش هيفرق كام؟” The chat asks for the current marketing cost. A short answer such as “٣٠ ألف جنيه” continues the calculation.
4. To calculate a closing balance, give either the planned closing balance or the opening cash, receipts and payments for the same period.

## Monthly schedules and financial inputs

| Question | Cash or statement input |
| --- | --- |
| When does the cash balance fall below the floor? | Monthly cash receipts, payments, opening balance and cash floor |
| How much funding do I need and when should it arrive? | Maximum month-end shortfall and first month below the floor. Ask to apply the funding to see a revised plan with one deposit. |
| What if I cut marketing or change payroll, rent, capex or local receipts? | Named line, amount or percentage, effective month, and whether the change repeats |
| What if I hire someone? | Start month, monthly salary and any one-time equipment cost and date |
| What if an invoice is late, moved forward or split? | Invoice identifier, original currency and cash month, and the replacement dates and amounts |
| What if local supplier prices change? | Percentage change from the invoice issue date, with existing cash dates |
| What if the USD exchange rate changes? | A percentage or an absolute EGP-per-USD rate from a specified month. Choose receipts, payments or both. |
| What if the floating loan rate changes? | Opening balance per month, annual rate where supplied and change in percentage points from the effective month |
| What happens when I apply two changes together? | Each operation is applied to the same copy of the plan, then compared with the baseline |
| What are my Poland features or finance ratios? | Matching income statement and balance sheet period, with explicit revised amounts for a what-if ratio |

The paperclip accepts `.xlsx` and `.csv`, up to 2 MiB. Standard project workbooks and monthly cash CSVs can open directly. For financial statements in different layouts, review and confirm the detected fields, periods, currency and units before using the file in chat. Statement values stay in their reported currency.

**monthly_cash_flow** supplies monthly lines, **operating_schedule** supplies the exchange rate and loan balance, and **invoices** supplies the original dates, exposure and currency. A monthly CSV needs `month`, `basis` (`actual` or `forecast`), `opening_cash`, and either named cash lines or `receipts` and `payments` totals. You can include individual lines, such as `marketing`, inside those totals. The importer counts each component once. Date values can use `YYYY-MM` or `YYYY-MM-DD`.

A statement-only file can answer questions about recognized financial items and ratios. For example, ask “من الملف كام صافي الربح وإجمالي الأصول في 2025؟” or “من الملف لو المبيعات زادت 10٪، كام صافي الربح وإجمالي التكاليف في 2025؟”. A cash scenario needs monthly cash data for the relevant period and any detail needed for the requested change. File calculations use the current attachment in the browser session.

Cash calculations use EGP and round the monthly totals to cents. For an absolute exchange rate, the planned EGP value and the existing rate determine the underlying USD exposure. An invoice moved outside the forecast is removed from its old month and reported outside the horizon. Historical months without a cash floor can show balances. A funding recommendation needs an explicit floor. Ratio calculations report a missing input or zero denominator.

## Test

Run the workbook reconciliation and financial tests with `python -m pytest tests/test_workbook_upload.py tests/test_simulation.py tests/test_financial_scenarios.py`. For user questions, see the [live benchmark](../../tests/simulation_live/README.md).
