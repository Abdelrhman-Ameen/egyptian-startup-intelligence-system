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


def features(book: Workbook, requested, *, year=None, basis=None, overrides=None):
    rows = [row for row in book.statements if (year is None or row.period_end.year == year)
            and (basis is None or row.basis == basis)]
    if not rows:
        raise ValueError("مفيش قوائم مالية للفترة المطلوبة في الملف.")
    statement = max(rows, key=lambda row: (row.basis == "actual", row.period_end))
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
