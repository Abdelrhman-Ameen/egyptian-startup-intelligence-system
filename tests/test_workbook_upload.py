from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from src.simulation.engine import Adjustment, compare
from src.simulation.features import features
from src.simulation.models import Workbook, money
from src.simulation.workbook import prepare_upload, reviewed_statements


EXAMPLES = Path(__file__).parents[1] / "data/financial-examples"
FIXTURES = sorted(EXAMPLES.rglob("*.xlsx"))


@pytest.mark.parametrize("file", FIXTURES, ids=lambda file: file.stem)
def test_financial_layouts_share_the_same_normalized_values_and_scenarios(file):
    reference_name = f"{file.name[:9]}_Python.xlsx"
    canonical = EXAMPLES / "company-financials-python-2026-11-20" / reference_name
    expected, _ = prepare_upload(canonical.read_bytes(), "xlsx", canonical.name)
    book, review = prepare_upload(file.read_bytes(), "xlsx", file.name)
    if review:
        periods = {period["id"]: {"currency": period["currency"] or "EGP", "scale": period["scale"] or 1}
                   for sheet in review["statements"] for period in sheet["periods"]}
        mappings = {item["id"]: next((s["field"] for s in item["suggestions"] if s["method"] == "exact_alias"), "")
                    for sheet in review["statements"] for item in sheet["items"]}
        result = reviewed_statements({"analysis": review, "periods": periods, "mappings": mappings, "reviewed": True})
        book = Workbook(months=book.months, invoices=book.invoices, statements=result.statements)
    assert book.months == expected.months
    assert book.invoices == expected.invoices
    actual, ratios = features(book, ["Attr4", "Attr23", "gross_margin", "interest_coverage"], year=2025, basis="actual")
    reference, reference_ratios = features(expected, ratios.keys(), year=2025, basis="actual")
    assert all(money(actual.amounts[name]) == money(value) for name, value in reference.amounts.items())
    assert all(item["value"] == pytest.approx(reference_ratios[name]["value"]) for name, item in ratios.items())

    changes = [Adjustment(month=date(2026, 3, 1), line="marketing", amount=Decimal(-4000)),
               Adjustment(month=date(2026, 8, 1), line="payroll", amount=Decimal(2500))]
    comparison = compare(book, changes, year=2026, basis="forecast")
    for month, baseline, scenario in zip(range(1, 13), comparison.base.rows, comparison.scenario.rows, strict=True):
        assert scenario.receipts == baseline.receipts
        assert scenario.payments == baseline.payments - (4000 if month >= 3 else 0) + (2500 if month >= 8 else 0)
        assert scenario.closing - baseline.closing == 4000 * max(0, month - 2) - 2500 * max(0, month - 7)
    assert compare(book, [], year=2026, basis="forecast").scenario == comparison.base


def test_csv_monthly_totals_include_only_the_residual_beside_itemized_values():
    payload = ("month;basis;opening_cash;receipts;payments;marketing\n"
               "2026-01;forecast;100000;30000;40000;5000\n"
               "2026-02;forecast;90000;40000;35000;6000\n").encode("utf-8-sig")
    book, review = prepare_upload(payload, "csv", "cash.csv")
    assert review is None
    changed = compare(book, [Adjustment(month=date(2026, 1, 1), line="marketing", percent=Decimal(-20))])
    assert [row.payments for row in changed.base.rows] == [40000, 35000]
    assert [row.receipts for row in changed.scenario.rows] == [30000, 40000]
    assert [row.closing for row in changed.scenario.rows] == [91000, 97200]
    with pytest.raises(ValueError, match="payroll"):
        compare(book, [Adjustment(month=date(2026, 1, 1), line="payroll", amount=Decimal(500))])
