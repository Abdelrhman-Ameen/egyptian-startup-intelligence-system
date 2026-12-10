from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from src.simulation.engine import Adjustment, cash_status, choose_months, compare
from src.simulation.features import statement_for_months
from src.simulation.workbook import read_workbook


FIXTURES = Path(__file__).parents[1] / "data/financial-examples/company-financials-python-2026-11-20"


def load(name):
    return read_workbook((FIXTURES / f"{name}_Python.xlsx").read_bytes())


@pytest.mark.parametrize("name", ["Company_A", "Company_B", "Company_C"])
def test_statement_comes_from_the_cash_plan_year(name):
    book = load(name)
    months = choose_months(book, None, None)
    statement = statement_for_months(book, months)
    assert statement.period_end.year == months[0].month.year
    assert statement.basis == months[0].basis


def test_statement_falls_back_to_the_same_year_before_giving_up():
    book = load("Company_A")
    months = choose_months(book, 2025, "actual")
    assert statement_for_months(book, months).period_end == date(2025, 12, 31)
    forecasts = book.model_copy(update={"statements": [row for row in book.statements if row.basis == "forecast"]})
    assert statement_for_months(forecasts, months) is None


def test_cash_under_the_floor_is_not_a_deficit():
    plan = compare(load("Company_B"), []).base
    assert all(row.closing >= 0 for row in plan.rows)
    assert cash_status(plan) == ("below_floor", date(2026, 1, 1))


def test_negative_cash_is_a_deficit():
    book = load("Company_B")
    plan = compare(book, [Adjustment(month=date(2026, 3, 1), line="marketing", amount=Decimal(5_000_000))]).scenario
    status, month = cash_status(plan)
    assert status == "deficit"
    assert month == next(row.month for row in plan.rows if row.closing < 0)


def test_healthy_cash_is_covered():
    assert cash_status(compare(load("Company_A"), []).base) == ("covered", None)
