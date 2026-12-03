"""Map the project's canonical Excel sheets to the simulation input contract."""

from datetime import date
from decimal import Decimal
import re

from ..financial_import.mappings import normalize_label
from ..financial_import.preparation import NoStatementsFound, analyze_workbook, confirm_workbook
from ..financial_import.readers import ImportProblem, MAX_UPLOAD, preview_sheet, read_xlsx
from ..financial_import.statements import FIELDS, parse_amount
from .models import CASH_FIELDS, INFLOWS, OUTFLOWS, CashMonth, Invoice, Statement, Workbook, money


TABLE_KEYS = {
    "monthly_cash_flow": {"month", "basis", "opening_cash"},
    "operating_schedule": {"month", "basis", "egp_per_usd"},
    "invoices": {"invoice_id", "issue_month", "cash_month"},
}
HEADER_ALIASES = {
    "period": "month", "الشهر": "month", "نوع الفتره": "basis", "نوع الفترة": "basis",
    "رصيد اول الفترة": "opening_cash", "رصيد اول الشهر": "opening_cash", "رصيد اخر الفترة": "closing_cash",
    "اجمالي التحصيل": "total_inflows", "اجمالي المدفوعات": "total_outflows",
    "total receipts": "total_inflows", "receipts": "total_inflows", "total payments": "total_outflows", "payments": "total_outflows",
    "usd receipts in egp": "usd_customer_receipts_egp", "usd supplier payments in egp": "usd_supplier_payments_egp",
    "capital expenditure": "capex", "side": "direction", "amount in currency": "amount_original", "amount in egp": "amount_egp",
}
BASIS_ALIASES = {"sample actual": "actual", "base plan": "forecast", "فعلي": "actual", "توقع": "forecast", "تقديري": "forecast", "افتتاحي": "opening"}


def _value(cell):
    if isinstance(cell, dict):
        return cell.get("value") if cell.get("status") == "formula_cached" else None
    return cell


def _header(cell):
    label = normalize_label(_value(cell))
    return HEADER_ALIASES.get(label, label.replace(" ", "_"))


def _table(sheets, name, *, allow_csv=False):
    names = {name.replace("_", " ")}
    if name == "invoices":
        names.add("ar and ap")
    if allow_csv:
        names.add("csv")
    keys = TABLE_KEYS.get(name)
    sheet = next((sheet for sheet in sheets if normalize_label(sheet["name"]) in names), None)

    def find_header(candidate):
        return next((index for index, row in enumerate(candidate["rows"][:40])
                     if keys is None or keys <= set(map(_header, row))), None)

    if sheet is None and name in {"monthly_cash_flow", "invoices"}:
        matching = [candidate for candidate in sheets if find_header(candidate) is not None]
        if len(matching) > 1:
            raise ImportProblem(f"فيه أكتر من جدول ينطبق عليه {name}. حدد الجدول اللي هنستخدمه في الملف.")
        sheet = next(iter(matching), None)
    if not sheet or not sheet["rows"]:
        return []
    header_at = find_header(sheet)
    if header_at is None:
        if normalize_label(sheet["name"]) != "csv":
            raise ImportProblem(f"جدول {name} محتاج الأعمدة {', '.join(sorted(keys))}.")
        return []
    headers = list(map(_header, sheet["rows"][header_at]))
    columns = [header for header in headers if header]
    if len(set(columns)) != len(columns):
        raise ImportProblem(f"فيه أعمدة مكررة في شيت {name}.")
    return [{header: _value(row[index]) if index < len(row) else None for index, header in enumerate(headers) if header}
            for row in sheet["rows"][header_at + 1:] if any(cell not in (None, "") for cell in row)]


def _amount(row, field, *, optional=False):
    raw = row.get(field)
    if raw is None or raw == "":
        if optional:
            return None
        raise ImportProblem(f"القيمة المطلوبة لعمود {field} ناقصة أو معادلتها محتاجة إعادة حفظ في Excel.")
    return parse_amount(str(raw))


def _basis(value):
    label = normalize_label(value)
    return BASIS_ALIASES.get(label, label)


def _month(value):
    raw = str(value)
    return date.fromisoformat(f"{raw}-01" if re.fullmatch(r"\d{4}-\d{2}", raw) else raw).replace(day=1)


def _scale(row):
    scale = _amount(row, "unit_multiplier", optional=True)
    if scale is None:
        return Decimal(1)
    if scale not in (1, 1000, 1000000):
        raise ImportProblem("مضاعف وحدة المبلغ لازم يبقى 1 أو 1000 أو 1000000.")
    return scale


def _visual_operations(sheets):
    sheet = next((item for item in sheets if normalize_label(item["name"]) == "operations and debt"), None)
    if sheet is None:
        return []
    aliases = {"period": "month", "basis": "basis", "fx rate": "egp_per_usd",
               "opening bank loan principal": "opening_debt", "floating annual interest rate": "annual_interest_rate"}
    columns = {}
    for row in sheet["rows"]:
        label = normalize_label(row[0] if row else "")
        field = "month" if len(row) > 1 and normalize_label(row[1]) == "period" else aliases.get(label)
        if field:
            columns[field] = row[2:]
    if not {"month", "basis"} <= columns.keys():
        return []
    return [{field: _value(values[index]) if index < len(values) else None for field, values in columns.items()}
            for index, cell in enumerate(columns["month"]) if _value(cell) not in (None, "")]


def _cash_workbook(sheets, *, allow_csv=False):
    monthly = _table(sheets, "monthly_cash_flow", allow_csv=allow_csv)
    operating = {}
    for row in _table(sheets, "operating_schedule") or _visual_operations(sheets):
        key = (_month(row["month"]), _basis(row["basis"]))
        if key in operating:
            raise ImportProblem("جدول التشغيل فيه شهر مكرر لنفس نوع الفترة.")
        operating[key] = row
    months = []
    closing_by_month = {}
    for row in monthly:
        month, basis = _month(row["month"]), _basis(row["basis"])
        detail = {**row, **operating.get((month, basis), {})}
        currency = normalize_label(row.get("reporting_currency") or row.get("currency") or "EGP")
        if currency not in {"egp", "egyptian pounds", "جنيه مصري"}:
            raise ImportProblem("جدول المحاكاة الشهري لازم يكون بالجنيه المصري. القوائم تُقرأ بعملتها الأصلية.")
        scale = _scale(row)
        lines = {key: money(_amount(row, key) * scale) for key in CASH_FIELDS if key in row}
        for fields, total, remainder in ((INFLOWS, "total_inflows", "unallocated_receipts"),
                                         (OUTFLOWS, "total_outflows", "unallocated_payments")):
            shown = _amount(row, total, optional=True)
            subtotal = sum((lines[key] for key in fields if key in lines), Decimal(0))
            if shown is not None:
                difference = money(shown * scale) - subtotal
                if difference < -Decimal("0.01"):
                    raise ImportProblem(f"إجمالي {total} أقل من مجموع بنوده في {month:%Y-%m}.")
                if difference > 0 or not any(key in lines for key in fields):
                    lines[remainder] = max(Decimal(0), difference)
            elif not any(key in lines for key in fields):
                raise ImportProblem("جدول الكاش محتاج قيم للتحصيل والمدفوعات لكل شهر.")
        floor = _amount(row, "cash_floor", optional=True)
        debt = _amount(detail, "opening_debt", optional=True)
        opening = money(_amount(row, "opening_cash") * scale)
        closing = money(opening + sum(lines.get(key, 0) for key in INFLOWS) - sum(lines.get(key, 0) for key in OUTFLOWS))
        reported = _amount(row, "closing_cash", optional=True)
        if reported is not None and abs(money(reported * scale) - closing) > Decimal("0.01"):
            raise ImportProblem(f"رصيد آخر الشهر في {month:%Y-%m} مختلف عن الافتتاحي زائد التحصيل ناقص المدفوعات.")
        closing_by_month[month, basis] = closing
        months.append(CashMonth(month=month, basis=basis,
                                opening_cash=opening, cash_floor=floor * scale if floor is not None else None,
                                egp_per_usd=_amount(detail, "egp_per_usd", optional=True),
                                opening_debt=debt * _scale(detail) if debt is not None else None,
                                annual_interest_rate=_amount(detail, "annual_interest_rate", optional=True), lines=lines))
    invoices = [
        Invoice(invoice_id=row["invoice_id"], direction=row["direction"], currency=row["currency"],
                issue_month=_month(row["issue_month"]), cash_month=_month(row["cash_month"]),
                amount_original=_amount(row, "amount_original"), amount_egp=_amount(row, "amount_egp"))
        for row in _table(sheets, "invoices")
    ]
    ordered = sorted(months, key=lambda row: (row.basis, row.month))
    for previous, current in zip(ordered, ordered[1:]):
        if (previous.basis == current.basis and previous.month.year == current.month.year
                and previous.month.month + 1 == current.month.month
                and abs(closing_by_month[previous.month, previous.basis] - current.opening_cash) > Decimal("0.01")):
            raise ImportProblem(f"الرصيد الافتتاحي في {current.month:%Y-%m} مختلف عن رصيد إقفال الشهر اللي قبله.")
    return Workbook(months=sorted(months, key=lambda row: (row.month, row.basis)),
                    invoices=sorted(invoices, key=lambda row: row.invoice_id))


def _canonical_statements(sheets):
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
    return statements


def read_workbook(content: bytes) -> Workbook:
    if not 0 < len(content) <= MAX_UPLOAD:
        raise ImportProblem("اختار ملف XLSX أقل من ٢ ميجابايت.")
    sheets = read_xlsx(content)
    book = _cash_workbook(sheets)
    statements = _canonical_statements(sheets)
    if not book.months and not statements:
        raise ImportProblem("محتاج شيت monthly_cash_flow أو قوائم بصيغة income_statement وbalance_sheet.")
    return Workbook(months=book.months, invoices=book.invoices, statements=statements)


def prepare_upload(content, file_format, filename, *, encoder=None):
    sheets = preview_sheet(content, file_format, None)["sheets"]
    book = _cash_workbook(sheets, allow_csv=file_format == "csv")
    if file_format == "csv" and book.months:
        return book, None
    # Recognize the fixed legacy workbook contract. New layouts get the reviewed normalizer.
    if all(any(sheet["name"] == name and sheet["rows"][0][:len(columns)] == columns and
               not {"currency", "reporting_currency", "unit_multiplier"}.intersection(map(_header, sheet["rows"][0])) for sheet in sheets)
           for name, columns in (("income_statement", ["period_start", "period_end", "basis"]),
                                 ("balance_sheet", ["period_end", "basis", "cash_balance"]),
                                 ("monthly_cash_flow", ["month", "basis", "opening_cash"]))):
        return Workbook(months=book.months, invoices=book.invoices, statements=_canonical_statements(sheets)), None
    try:
        review = analyze_workbook(sheets, filename, encoder=encoder)
    except NoStatementsFound as error:
        if book.months:
            return book, None
        raise ImportProblem("محتاج جدول قوائم مالية فيه بنود وفترات، أو جدول كاش شهري فيه الرصيد والتحصيل والمدفوعات.") from error
    return book, review


def reviewed_statements(review):
    normalized = confirm_workbook(review)["dataframe"]["data"]
    statements = []
    for row in normalized:
        if any(item.get("period_alignment") == "conflict" for item in row["missing_inputs"].values()):
            raise ImportProblem("تواريخ بداية الفترة مش متطابقة بين القوائم. راجعها قبل استخدام الملف.")
        if conflict := next((warning for warning in row["warnings"] if warning.startswith("Conflicting values")), ""):
            raise ImportProblem(conflict)
        values = {field: parse_amount(row[field]) for field in FIELDS if row[field] is not None}
        if values:
            statements.append(Statement(period_start=row["period_start"], period_end=row["period_end"],
                                        basis=row["basis"], currency=row["currency"], amounts=values))
    if not statements:
        raise ImportProblem("اختار بند مالي واحد على الأقل عشان نستخدم الملف في الشات.")
    return Workbook(statements=statements)
