"""Compute financial features from the selected, period-matched statements."""

from decimal import Decimal

from ..financial_import.statements import RATIOS
from .models import Workbook


FEATURES = {
    **RATIOS,
    "working_capital": ("رأس المال العامل", ("current_assets", "short_term_liabilities"), None),
    "debt_to_equity": ("إجمالي الالتزامات ÷ حقوق الملكية", ("total_liabilities",), "equity"),
    "cash_to_current_liabilities": ("النقد وما يعادله ÷ الالتزامات قصيرة الأجل", ("cash_balance",), "short_term_liabilities"),
    "gross_margin": ("مجمل الربح ÷ المبيعات", ("gross_profit",), "sales"),
    "interest_coverage": ("EBIT ÷ الفائدة", ("ebit",), "interest_expense"),
}


def select_statement(book: Workbook, *, year=None, basis=None, currency=None, month=None, period_end=None):
    rows = [row for row in book.statements if (year is None or row.period_end.year == year)
            and (basis is None or row.basis == basis) and (currency is None or row.currency == currency)
            and (month is None or row.period_end.month == month) and (period_end is None or row.period_end == period_end)]
    if not rows:
        raise ValueError("مفيش قوائم مالية للفترة المطلوبة في الملف.")
    statement = max(rows, key=lambda row: (row.basis == "actual", row.period_end))
    if len({row.currency for row in rows if (row.period_end, row.basis) == (statement.period_end, statement.basis)}) > 1:
        raise ValueError("الفترة دي موجودة بأكتر من عملة. حدد عملة القائمة اللي تحب تستخدمها.")
    return statement



def statement_for_months(book: Workbook, months):
    year, basis = months[0].month.year, months[0].basis
    for period in ({"year": year, "basis": basis}, {"year": year}):
        try:
            return select_statement(book, **period)
        except ValueError:
            continue
    return None

def features(book: Workbook, requested, *, year=None, basis=None, currency=None, month=None, period_end=None, overrides=None):
    statement = select_statement(book, year=year, basis=basis, currency=currency, month=month, period_end=period_end)
    values = {**statement.amounts, **(overrides or {})}
    if "sales" in (overrides or {}) and "total_sales" not in overrides and values.get("total_sales") == statement.amounts.get("sales"):
        values["total_sales"] = values["sales"]
    output = {}
    for key in requested or FEATURES:
        label, terms, denominator = FEATURES[key]
        required = terms if denominator is None else (*terms, denominator)
        missing = tuple(dict.fromkeys(field for field in required if field not in values))
        zero_denominator = denominator is not None and values.get(denominator) == 0
        value = None
        if not missing and not zero_denominator:
            numerator = values[terms[0]] - sum((values[field] for field in terms[1:]), Decimal(0))
            value = numerator if denominator is None else numerator / values[denominator]
        output[key] = {"label": label, "value": value, "missing": missing, "zero_denominator": zero_denominator}
    return statement, output
