# Cash-flow simulation

FinChat can compare the cash impact of decisions using an uploaded company workbook. The workbook stays in the browser tab as normalized data. Python applies the scenario and calculates the results. The chat model can interpret an ambiguous request using the question and available period labels.

## Try it locally

1. Start FinChat using the [RAG setup](../rag_chat/README.md).
2. In the chat, select **ارفع Excel للمحاكاة**. Use one of the [three synthetic company workbooks](../../data/financial-examples/company-financials-python-2026-11-20).
3. Ask for the base plan or describe a change. For example, ask “لو قللت التسويق ١٤ ألف جنيه شهريًا من فبراير 2026، رصيد ديسمبر هيفرق كام؟”
4. Use **إزالة الملف** to clear the active workbook and its conversation context.

## Supported questions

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

The workbook loader uses the canonical sheet layouts in the examples. **monthly_cash_flow** supplies monthly lines, **operating_schedule** supplies the exchange rate and loan balance, and **invoices** supplies the original dates, exposure and currency. **income_statement** and **balance_sheet** supply features for matching periods. A statement-only file can answer ratio questions.

Cash calculations use EGP and round the monthly totals to cents. For an absolute exchange rate, the planned EGP value and the existing rate determine the underlying USD exposure. An invoice moved outside the forecast is removed from its old month and reported outside the horizon. Historical months without a cash floor can show balances. A funding recommendation needs an explicit floor. Ratio calculations report a missing input or zero denominator.

## Test

Run the workbook reconciliation and financial tests with `python -m pytest tests/test_simulation.py tests/test_financial_scenarios.py`. For user questions, see the [live benchmark](../../tests/simulation_live/README.md).
