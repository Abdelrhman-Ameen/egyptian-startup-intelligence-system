"""Map the project's canonical Excel sheets to the simulation input contract."""

from datetime import date
from decimal import Decimal
import re

from ..financial_import.readers import ImportProblem, MAX_UPLOAD, read_xlsx
from ..financial_import.statements import FIELDS, parse_amount
from .models import CASH_FIELDS, CashMonth, Invoice, Statement, Workbook, money


def _table(sheets, name):
    sheet = next((sheet for sheet in sheets if re.sub(r"[^a-z0-9]+", "_", sheet["name"].casefold()) == name), None)
    if not sheet or not sheet["rows"]:
        return []
    headers, *rows = sheet["rows"]
    headers = [str(cell or "").strip().lower() for cell in headers]
    names = [header for header in headers if header]
    if len(set(names)) != len(names):
        raise ImportProblem(f"فيه أعمدة مكررة في شيت {name}.")
    return [{header: cell.get("value") if isinstance(cell, dict) else cell
             for header, cell in zip(headers, row) if header}
            for row in rows if row and row[0] not in ("", None)]


def _amount(row, field, *, optional=False):
    raw = row.get(field)
    if raw is None or raw == "":
        if optional:
            return None
        raise ImportProblem(f"القيمة المطلوبة لعمود {field} ناقصة أو معادلتها محتاجة إعادة حفظ في Excel.")
    return parse_amount(str(raw))


def read_workbook(content: bytes) -> Workbook:
    if not 0 < len(content) <= MAX_UPLOAD:
        raise ImportProblem("اختار ملف XLSX أقل من ٢ ميجابايت.")
    sheets = read_xlsx(content)
    monthly = _table(sheets, "monthly_cash_flow")
    operating = {(row["month"], row["basis"]): row for row in _table(sheets, "operating_schedule")}
    months = []
    for row in monthly:
        detail = operating.get((row["month"], row["basis"]), {})
        lines = {key: money(_amount(row, key)) for key in CASH_FIELDS if key in row}
        if not lines or not {"local_customer_receipts", "local_supplier_payments"} <= lines.keys():
            raise ImportProblem("شيت monthly_cash_flow محتاج أعمدة التحصيل المحلي ومدفوعات الموردين المحليين.")
        months.append(CashMonth(month=date.fromisoformat(row["month"]), basis=row["basis"],
                                opening_cash=_amount(row, "opening_cash"), cash_floor=_amount(row, "cash_floor", optional=True),
                                egp_per_usd=_amount(detail, "egp_per_usd", optional=True),
                                opening_debt=_amount(detail, "opening_debt", optional=True),
                                annual_interest_rate=_amount(detail, "annual_interest_rate", optional=True), lines=lines))
    invoices = [
        Invoice(invoice_id=row["invoice_id"], direction=row["direction"], currency=row["currency"],
                issue_month=date.fromisoformat(row["issue_month"]), cash_month=date.fromisoformat(row["cash_month"]),
                amount_original=_amount(row, "amount_original"), amount_egp=_amount(row, "amount_egp"))
        for row in _table(sheets, "invoices")
    ]
    balances = {(row["period_end"], row["basis"]): row for row in _table(sheets, "balance_sheet")}
    statements = []
    for row in _table(sheets, "income_statement"):
        combined = {**row, **balances.get((row["period_end"], row["basis"]), {})}
        if "total_sales" not in combined and "sales" in combined:
            combined["total_sales"] = combined["sales"]
        amounts = {key: amount for key in (*FIELDS, "cost_of_sales", "gross_profit", "interest_expense")
                   if (amount := _amount(combined, key, optional=True)) is not None}
        if amounts:
            statements.append(Statement(period_start=date.fromisoformat(row["period_start"]),
                                        period_end=date.fromisoformat(row["period_end"]), basis=row["basis"], amounts=amounts))
    if not months and not statements:
        raise ImportProblem("محتاج شيت monthly_cash_flow أو قوائم بصيغة income_statement وbalance_sheet.")
    return Workbook(months=months, invoices=invoices, statements=statements)
