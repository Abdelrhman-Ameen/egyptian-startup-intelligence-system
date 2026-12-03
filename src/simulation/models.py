from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


CENT = Decimal("0.01")
BASIS = Literal["actual", "forecast", "opening"]
INFLOWS = ("local_customer_receipts", "usd_customer_receipts_egp", "loan_proceeds", "equity_injections", "unallocated_receipts")
OUTFLOWS = ("local_supplier_payments", "usd_supplier_payments_egp", "payroll", "rent_and_utilities", "marketing",
            "other_operating_payments", "interest_paid", "income_tax_paid", "capex", "principal_repaid", "dividends_paid",
            "unallocated_payments")
CASH_FIELDS = INFLOWS + OUTFLOWS

def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class CashMonth(Record):
    month: date
    basis: BASIS
    opening_cash: Decimal
    cash_floor: Decimal | None = Field(default=None, ge=0)
    egp_per_usd: Decimal | None = Field(default=None, gt=0)
    opening_debt: Decimal | None = Field(default=None, ge=0)
    annual_interest_rate: Decimal | None = Field(default=None, ge=0)
    lines: dict[str, Decimal] = Field(max_length=len(CASH_FIELDS))

    @model_validator(mode="after")
    def validate_lines(self):
        if self.month.day != 1 or not set(self.lines) <= set(CASH_FIELDS):
            raise ValueError("Invalid cash month or unknown cash line")
        if any(value < 0 for value in self.lines.values()):
            raise ValueError("Cash receipts and payments must be positive amounts")
        return self


class Invoice(Record):
    invoice_id: str = Field(min_length=1, max_length=60)
    direction: Literal["AR", "AP"]
    issue_month: date
    cash_month: date
    currency: Literal["EGP", "USD"]
    amount_original: Decimal = Field(gt=0)
    amount_egp: Decimal = Field(gt=0)

    @model_validator(mode="after")
    def validate_invoice(self):
        if self.issue_month.day != 1 or self.cash_month.day != 1 or self.issue_month > self.cash_month:
            raise ValueError("Invalid invoice months")
        if self.currency == "EGP" and self.amount_original != self.amount_egp:
            raise ValueError("EGP invoices must use the same amount in both columns")
        return self


class Statement(Record):
    period_start: date | None = None
    period_end: date
    basis: BASIS
    currency: str = Field(default="EGP", pattern=r"^[A-Z]{3}$")
    amounts: dict[str, Decimal] = Field(max_length=40)

    @model_validator(mode="after")
    def validate_period(self):
        if self.period_start and self.period_start > self.period_end:
            raise ValueError("Invalid statement date range")
        return self


class Workbook(Record):
    months: tuple[CashMonth, ...] = Field(default=(), max_length=120)
    invoices: tuple[Invoice, ...] = Field(default=(), max_length=390)
    statements: tuple[Statement, ...] = Field(default=(), max_length=20)

    @model_validator(mode="after")
    def validate_periods(self):
        periods = [(row.basis, row.month) for row in self.months]
        if len(set(periods)) != len(periods):
            raise ValueError("Duplicate cash month for the same basis")
        identifiers = [invoice.invoice_id.upper() for invoice in self.invoices]
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("Duplicate invoice ID")
        statement_keys = [(row.basis, row.period_end, row.currency) for row in self.statements]
        if len(set(statement_keys)) != len(statement_keys):
            raise ValueError("Duplicate statement for the same period, basis and currency")
        return self
