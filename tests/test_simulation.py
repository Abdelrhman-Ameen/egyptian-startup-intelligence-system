import asyncio
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from src.financial_import.readers import read_xlsx
from src.rag_chat.simulation_route import answer_from_workbook
from src.simulation.engine import Adjustment, Exchange, Hire, Installment, Interest, Reschedule, SupplierPrice, compare
from src.simulation.features import features
from src.simulation.models import money
from src.simulation.workbook import _table, read_workbook


FIXTURES = Path(__file__).parents[1] / "data/financial-examples/company-financials-python-2026-11-20"


@pytest.fixture(scope="module", params=sorted(FIXTURES.glob("*.xlsx")), ids=lambda path: path.stem)
def inputs(request):
    payload = request.param.read_bytes()
    return read_workbook(payload), read_xlsx(payload)


def test_workbook_matches_all_scenario_expectations(inputs):
    book, sheets = inputs
    for row in _table(sheets, "scenario_tests"):
        scenario_id = row["scenario_id"]
        month = date(2026, row.get("start_month") or 1, 1)
        amount = Decimal(str(row["amount_egp"] or 0))
        rate = Decimal(str(row["rate_change"] or 0)) * 100
        changes = []
        if scenario_id in {"CUT", "BOTH"}:
            changes.append(Adjustment(month=month, line="marketing", amount=-amount))
        if scenario_id == "HIRE":
            changes.append(Hire(month=month, monthly_salary=amount, equipment_cost=Decimal(str(row["one_time_cost_egp"]))))
        if scenario_id in {"FX", "BOTH"}:
            changes.append(Exchange(month=month, percent=rate))
        if scenario_id == "SUPPLIER":
            changes.append(SupplierPrice(month=month, percent=rate))
        if scenario_id == "RATE":
            changes.append(Interest(month=month, percentage_points=rate))
        if scenario_id == "DELAY":
            changes.append(Reschedule(invoice_id=row["invoice_id"],
                                      installments=[Installment(month=date(2026, row["new_cash_month"], 1))]))
        result = compare(book, changes, auto_fund=scenario_id == "FUND").scenario
        assert result.rows[-1].closing == Decimal(str(row["expected_year_end_cash"])), scenario_id
        assert min(item.closing for item in result.rows) == Decimal(str(row["expected_lowest_cash"])), scenario_id
        assert (result.first_below.month if result.first_below else None) == row["expected_first_month_below_floor"], scenario_id
        assert result.funding_needed == Decimal(str(row["expected_funding_gap"])), scenario_id


def test_actual_monthly_amounts_match_file_without_inventing_a_cash_floor(inputs):
    book, sheets = inputs
    result = compare(book, [], year=2025, basis="actual").scenario
    expected = [row for row in _table(sheets, "monthly_cash_flow") if row["basis"] == "actual"]
    assert [month.closing for month in result.rows] == [money(Decimal(str(row["closing_cash"]))) for row in expected]
    assert result.funding_needed is None


def test_feature_overrides_do_not_modify_original_statement(inputs):
    book, _ = inputs
    statement, snapshot = features(book, ["Attr4", "Attr23"], year=2025)
    assert snapshot["Attr4"]["value"] == statement.amounts["current_assets"] / statement.amounts["short_term_liabilities"]
    _, changed = features(book, ["Attr23"], year=2025, overrides={"net_profit": Decimal(100_000)})
    assert changed["Attr23"]["value"] == Decimal(100_000) / statement.amounts["sales"]
    assert features(book, ["Attr23"], year=2025)[1]["Attr23"] == snapshot["Attr23"]


def test_uploaded_statement_routes_ratio_requests_before_raw_values(inputs):
    book, _ = inputs
    result = asyncio.run(answer_from_workbook(None, "من قوائم 2025 الفعلية اطلع رأس المال العامل وغطاء الفائدة EBIT على مصروف الفائدة.", [], book))
    assert result.route == "features"
    assert set(result.facts["features"]) == {"working_capital", "interest_coverage"}

    revised = asyncio.run(answer_from_workbook(None, "من القوائم الفعلية 2025 عايز قيمة الـAttr1 لو إجمالي الأصول بقى ٥ مليون جنيه وصافي الربح ثابت.", [], book))
    assert revised.route == "features"
    feature = revised.facts["features"]["Attr1"]
    statement, _ = features(book, ["Attr1"], year=2025, basis="actual")
    assert Decimal(feature["value"]) == statement.amounts["net_profit"] / Decimal(5_000_000)
