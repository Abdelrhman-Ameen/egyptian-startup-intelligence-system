"""Evaluate cash decisions against the same untouched monthly plan."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import Field

from .models import INFLOWS, OUTFLOWS, Invoice, Record, Workbook, money


ZERO = Decimal(0)
HUNDRED = Decimal(100)
FX_LINES = ("usd_customer_receipts_egp", "usd_supplier_payments_egp")


class Adjustment(Record):
    month: date
    line: Literal["marketing", "payroll", "capex", "local_customer_receipts", "rent_and_utilities",
                  "other_operating_payments", "local_supplier_payments", "loan_proceeds", "equity_injections"]
    amount: Decimal | None = None
    percent: Decimal | None = None
    recurring: bool = True


class Hire(Record):
    month: date
    monthly_salary: Decimal = Field(gt=0)
    equipment_cost: Decimal = Field(default=ZERO, ge=0)
    equipment_month: date | None = None


class Exchange(Record):
    month: date
    percent: Decimal | None = None
    new_rate: Decimal | None = Field(default=None, gt=0)
    exposure: Literal["both", "income", "expenses"] = "both"


class Interest(Record):
    month: date
    percentage_points: Decimal


class SupplierPrice(Record):
    month: date
    percent: Decimal = Field(gt=-100)


class Installment(Record):
    month: date
    amount_original: Decimal | None = Field(default=None, gt=0)


class Reschedule(Record):
    invoice_id: str
    installments: tuple[Installment, ...] = Field(min_length=1, max_length=8)


@dataclass(frozen=True)
class CashResult:
    month: date
    opening: Decimal
    receipts: Decimal
    payments: Decimal
    closing: Decimal
    floor: Decimal | None


@dataclass(frozen=True)
class Forecast:
    rows: tuple[CashResult, ...]
    first_below: date | None
    funding_needed: Decimal | None


@dataclass(frozen=True)
class Comparison:
    base: Forecast
    scenario: Forecast
    unplanned_installments: tuple[date, ...]
    funding_deposit: Decimal
    funding_month: date | None


Operation = Adjustment | Hire | Exchange | Interest | SupplierPrice | Reschedule


def choose_months(book: Workbook, year: int | None, basis: str | None):
    relevant = [row for row in book.months if year is None or row.month.year == year]
    basis = basis or ("forecast" if any(row.basis == "forecast" for row in relevant) else "actual")
    available = [row for row in relevant if row.basis == basis]
    if not available:
        raise ValueError("مفيش شيت كاش شهري للفترة دي.")
    year = year or max(row.month.year for row in available)
    rows = tuple(sorted((row for row in available if row.month.year == year), key=lambda row: row.month))
    if not rows:
        raise ValueError("السنة دي مش موجودة في جدول الكاش.")
    if any((b.month.year - a.month.year) * 12 + b.month.month - a.month.month != 1 for a, b in zip(rows, rows[1:])):
        raise ValueError("فيه شهر ناقص في جدول الكاش.")
    return rows


def _invoice_line(invoice: Invoice):
    if invoice.direction == "AR":
        return "usd_customer_receipts_egp" if invoice.currency == "USD" else "local_customer_receipts"
    return "usd_supplier_payments_egp" if invoice.currency == "USD" else "local_supplier_payments"


def _report(months, working, floor):
    balance = money(months[0].opening_cash)
    results = []
    for source in months:
        row = working[source.month]
        receipts = money(sum((row.get(key, ZERO) for key in INFLOWS), ZERO))
        payments = money(sum((row.get(key, ZERO) for key in OUTFLOWS), ZERO))
        limit = floor if floor is not None else source.cash_floor
        closing = money(balance + receipts - payments)
        results.append(CashResult(source.month, balance, receipts, payments, closing, limit))
        balance = closing
    first = next((row.month for row in results if row.floor is not None and row.closing < row.floor), None)
    need = (max(ZERO, *(row.floor - row.closing for row in results))
            if all(row.floor is not None for row in results) else None)
    return Forecast(tuple(results), first, need)



def cash_status(forecast: Forecast):
    negative = next((row.month for row in forecast.rows if row.closing < 0), None)
    if negative:
        return "deficit", negative
    if forecast.first_below:
        return "below_floor", forecast.first_below
    return "covered", None

def compare(book: Workbook, operations: list[Operation], *, year=None, basis=None, floor=None, auto_fund=False):
    if floor is not None and floor < 0:
        raise ValueError("حد الأمان لازم يبقى صفر أو أكبر.")
    months = choose_months(book, year, basis)
    originals = {row.month: row.lines for row in months}
    working = {month: dict(lines) for month, lines in originals.items()}
    ledger = {invoice.invoice_id.upper(): invoice for invoice in book.invoices}
    replacements = {}
    supplier_prices = [operation for operation in operations if isinstance(operation, SupplierPrice)]
    if len(supplier_prices) > 1:
        raise ValueError("حدد تغيير سعر واحد لكل مورد في السيناريو.")
    supplier_price = next(iter(supplier_prices), None)
    outside = set()

    for operation in operations:
        if isinstance(operation, Reschedule):
            key = operation.invoice_id.upper()
            invoice = ledger.get(key)
            if invoice is None:
                raise ValueError("رقم الفاتورة مش موجود في الملف.")
            if invoice.cash_month not in working or key in replacements:
                raise ValueError("اختار فاتورة واحدة موعدها الأصلي جوه فترة الخطة.")
            if any(leg.month < invoice.issue_month or leg.month.day != 1 for leg in operation.installments):
                raise ValueError("تاريخ الدفعة لازم يكون شهر محدد بعد إصدار الفاتورة أو في نفس الشهر.")
            amounts = [leg.amount_original for leg in operation.installments]
            if amounts == [None]:
                amounts = [invoice.amount_original]
            if any(amount is None for amount in amounts):
                raise ValueError("حدد مبلغ كل دفعة في عملة الفاتورة.")
            if invoice.direction == "AR" and sum(amounts) != invoice.amount_original:
                raise ValueError("مجموع دفعات العميل لازم يطابق مبلغ الفاتورة. راجع المبلغ المتبقي.")
            replacements[key] = tuple(zip((leg.month for leg in operation.installments), amounts, strict=True))
        elif operation.month not in working:
            raise ValueError("شهر بداية التغيير مش جوه الخطة المختارة.")

    if supplier_price and not ledger:
        raise ValueError("محتاج جدول فواتير الموردين وتواريخ الإصدار والدفع لتطبيق تغيير السعر.")
    invoice_additions = []
    for key, invoice in ledger.items():
        change_price = (supplier_price and invoice.direction == "AP" and invoice.currency == "EGP"
                        and invoice.issue_month >= supplier_price.month)
        if key not in replacements and not change_price:
            continue
        if invoice.cash_month not in working:
            continue
        line = _invoice_line(invoice)
        if line not in working[invoice.cash_month]:
            raise ValueError("بند الفاتورة الأصلي مش موجود في خطة الكاش.")
        working[invoice.cash_month][line] -= money(invoice.amount_egp)
        factor = invoice.amount_egp / invoice.amount_original
        if change_price:
            factor *= 1 + supplier_price.percent / HUNDRED
        legs = replacements.get(key, ((invoice.cash_month, invoice.amount_original),))
        for month, amount in legs:
            if month in working:
                invoice_additions.append((month, line, amount * factor))
            else:
                outside.add(month)
    if any(value < 0 for row in working.values() for value in row.values()):
        raise ValueError("قيمة الفواتير المتأثرة أكبر من بند الكاش الأصلي في الشهر.")
    for month, line, amount in invoice_additions:
        working[month][line] = working[month].get(line, ZERO) + amount

    # Reprice the dated USD exposure after invoice dates are updated.
    for operation in sorted(operations, key=lambda item: isinstance(item, Exchange)):
        if isinstance(operation, (Reschedule, SupplierPrice)):
            continue
        if isinstance(operation, Hire):
            for month in working:
                if month >= operation.month:
                    working[month]["payroll"] = working[month].get("payroll", ZERO) + operation.monthly_salary
            if operation.equipment_cost:
                equipment = operation.equipment_month or operation.month
                if equipment not in working:
                    raise ValueError("شهر دفع التجهيزات مش جوه الخطة المختارة.")
                working[equipment]["capex"] = working[equipment].get("capex", ZERO) + operation.equipment_cost
            continue
        for source in months:
            month = source.month
            if month < operation.month:
                continue
            row = working[month]
            if isinstance(operation, Adjustment):
                if not operation.recurring and month != operation.month:
                    continue
                if (operation.amount is None) == (operation.percent is None):
                    raise ValueError("حدد تغيير بالمبلغ أو بالنسبة.")
                if operation.line not in row and (operation.percent is not None or operation.line not in {"capex", "equity_injections"}):
                    raise ValueError(f"البند {operation.line} مش موجود في جدول الكاش لشهر {month:%Y-%m}.")
                current = row.get(operation.line, ZERO)
                delta = operation.amount if operation.amount is not None else current * operation.percent / HUNDRED
                row[operation.line] = money(current + delta)
                if row[operation.line] < 0:
                    raise ValueError("التخفيض أكبر من المبلغ الموجود في أحد الشهور.")
            elif isinstance(operation, Interest):
                if source.opening_debt is None or "interest_paid" not in row:
                    raise ValueError("محتاج رصيد أول الشهر للقرض ومدفوع الفايدة، وهل القرض متغير.")
                monthly_principal = source.opening_debt / 12
                delta = operation.percentage_points / HUNDRED
                if source.annual_interest_rate is None:
                    increment = money(monthly_principal * delta)
                else:
                    old = source.annual_interest_rate
                    increment = money(monthly_principal * (old + delta)) - money(monthly_principal * old)
                row["interest_paid"] += increment
                if row["interest_paid"] < 0:
                    raise ValueError("التخفيض يخلي الفايدة الشهرية بالسالب.")
            elif isinstance(operation, Exchange):
                if (operation.percent is None) == (operation.new_rate is None):
                    raise ValueError("حدد سعر الدولار الجديد أو نسبة التغيير.")
                if operation.new_rate is not None:
                    if source.egp_per_usd is None:
                        raise ValueError("حدد سعر الصرف الأساسي لكل شهر للتغيير إلى سعر جديد.")
                    multiplier = operation.new_rate / source.egp_per_usd
                else:
                    multiplier = 1 + operation.percent / HUNDRED
                if multiplier <= 0:
                    raise ValueError("سعر الصرف لازم يبقى موجب.")
                lines = FX_LINES if operation.exposure == "both" else (FX_LINES[operation.exposure == "expenses"],)
                if any(line not in row for line in lines):
                    raise ValueError("محتاج بنود التحصيل أو الدفع بالدولار مفصولة في شيت الكاش.")
                for line in lines:
                    row[line] = money(row[line] * multiplier)

    base = _report(months, originals, floor)
    forecast = _report(months, working, floor)
    if auto_fund and forecast.funding_needed is None:
        raise ValueError("حدد حد الأمان عشان أحسب التمويل المطلوب.")
    deposit = forecast.funding_needed if auto_fund else ZERO
    if deposit and forecast.first_below:
        current = working[forecast.first_below]
        current["equity_injections"] = current.get("equity_injections", ZERO) + deposit
    scenario = _report(months, working, floor) if deposit else forecast
    return Comparison(base, scenario, tuple(sorted(outside)), deposit, forecast.first_below if deposit else None)
