"""Unified API routes for Dashboard, ML Prediction/SHAP, Interactive Simulation, Samples, and Market Intel."""

from __future__ import annotations

from contextlib import closing
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from scripts.rag_library import connect_readonly, searchable

from ..prediction import compute_survival_and_growth, predict_distress
from ..simulation.engine import (
    Adjustment,
    Exchange,
    Hire,
    Installment,
    Interest,
    Reschedule,
    SupplierPrice,
    cash_status,
    choose_months,
    compare,
)
from ..simulation.features import FEATURES, select_statement, statement_for_months
from ..simulation.models import Statement, Workbook
from ..simulation.workbook import prepare_upload


REPO = Path(__file__).resolve().parents[2]
SAMPLES_DIR = REPO / "data" / "financial-examples" / "company-financials-python-2026-11-20"
SAMPLES: dict[str, dict[str, str]] = {
    "company_a": {
        "id": "company_a",
        "file": "Company_A_Python.xlsx",
        "name_ar": "شركة أ — شركة مستقرة بسيولة قوية",
        "name_en": "Company A — Healthy Liquidity & Growth",
        "desc_ar": "24 شهر تدفق نقدي + فواتير + قوائم 2024/2025 (مخاطر منخفضة).",
    },
    "company_b": {
        "id": "company_b",
        "file": "Company_B_Python.xlsx",
        "name_ar": "شركة ب — ضغط سيولة متوسط",
        "name_en": "Company B — Tight Cash & Watchlist",
        "desc_ar": "تختبر حد الأمان للكاش مع فواتير مستحقة وسيناريوهات تمويل.",
    },
    "company_c": {
        "id": "company_c",
        "file": "Company_C_Python.xlsx",
        "name_ar": "شركة ج — مخاطر مالية مرتفعة",
        "name_en": "Company C — Elevated Distress Risk",
        "desc_ar": "نسب مديونية وتكاليف أعلى من العتبة الحرجة لإظهار تحليل SHAP.",
    },
}


class StartupProfile(BaseModel):
    model_config = ConfigDict(extra="ignore")
    company_name: str = Field(default="شركتي الناشئة", max_length=120)
    sector: str = Field(default="retail_food", max_length=60)
    stage: str = Field(default="early_revenue", max_length=40)
    team_size: int = Field(default=8, ge=1, le=5000)
    founding_year: int = Field(default=2024, ge=1990, le=2030)
    fx_exposure: Literal["low", "medium", "high"] = "medium"
    cash_floor: float | None = Field(default=None, ge=0)
    notes: str = Field(default="", max_length=400)


class DashboardOverviewInput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    simulation: Workbook | None = None
    manual_financials: dict[str, float] | None = None
    profile: StartupProfile | None = None
    year: int | None = Field(default=None, ge=2000, le=2100)
    basis: Literal["actual", "forecast", "opening"] | None = None


class SampleLoadInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sample_id: Literal["company_a", "company_b", "company_c"]


class SimInstallment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    month: date
    amount_original: Decimal | None = Field(default=None, gt=0)


class SimOperation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["adjustment", "hire", "exchange", "interest", "supplier_price", "reschedule"]
    month: date | None = None
    line: Literal[
        "marketing",
        "payroll",
        "capex",
        "local_customer_receipts",
        "rent_and_utilities",
        "other_operating_payments",
        "local_supplier_payments",
        "loan_proceeds",
        "equity_injections",
    ] | None = None
    amount: Decimal | None = None
    percent: Decimal | None = None
    recurring: bool = True
    monthly_salary: Decimal | None = Field(default=None, gt=0)
    equipment_cost: Decimal = Field(default=Decimal(0), ge=0)
    equipment_month: date | None = None
    new_rate: Decimal | None = Field(default=None, gt=0)
    exposure: Literal["both", "income", "expenses"] = "both"
    percentage_points: Decimal | None = None
    invoice_id: str | None = Field(default=None, max_length=60)
    installments: list[SimInstallment] = Field(default_factory=list, max_length=8)


class SimulateInput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    simulation: Workbook
    operations: Annotated[list[SimOperation], Field(max_length=12)] = Field(default_factory=list)
    year: int | None = Field(default=None, ge=2000, le=2100)
    basis: Literal["actual", "forecast", "opening"] | None = None
    floor: Decimal | None = Field(default=None, ge=0)
    auto_fund: bool = False


def _to_engine_op(op: SimOperation):
    if op.kind == "adjustment":
        if op.month is None or op.line is None:
            raise ValueError("حدد الشهر والبند للتعديل النقدي.")
        return Adjustment(
            month=op.month.replace(day=1),
            line=op.line,
            amount=op.amount,
            percent=op.percent,
            recurring=op.recurring,
        )
    if op.kind == "hire":
        if op.month is None or op.monthly_salary is None:
            raise ValueError("حدد شهر التعيين والراتب الشهري.")
        return Hire(
            month=op.month.replace(day=1),
            monthly_salary=op.monthly_salary,
            equipment_cost=op.equipment_cost,
            equipment_month=op.equipment_month.replace(day=1) if op.equipment_month else None,
        )
    if op.kind == "exchange":
        if op.month is None:
            raise ValueError("حدد شهر بداية تغير سعر الصرف.")
        return Exchange(
            month=op.month.replace(day=1),
            percent=op.percent,
            new_rate=op.new_rate,
            exposure=op.exposure,
        )
    if op.kind == "interest":
        if op.month is None or op.percentage_points is None:
            raise ValueError("حدد الشهر ونسبة تغير الفائدة.")
        return Interest(month=op.month.replace(day=1), percentage_points=op.percentage_points)
    if op.kind == "supplier_price":
        if op.month is None or op.percent is None:
            raise ValueError("حدد الشهر ونسبة تغير أسعار الموردين.")
        return SupplierPrice(month=op.month.replace(day=1), percent=op.percent)
    if not op.invoice_id or not op.installments:
        raise ValueError("حدد رقم الفاتورة وتواريخ السداد الجديدة.")
    return Reschedule(
        invoice_id=op.invoice_id,
        installments=tuple(
            Installment(month=leg.month.replace(day=1), amount_original=leg.amount_original)
            for leg in op.installments
        ),
    )


def _amounts_from_inputs(
    workbook: Workbook | None,
    manual_financials: dict[str, float] | None,
    year: int | None,
    basis: str | None,
    months=None,
) -> tuple[Statement | None, dict[str, Decimal]]:
    statement: Statement | None = None
    if workbook and workbook.statements:
        if months:
            statement = statement_for_months(workbook, months)
        if statement is None:
            try:
                statement = select_statement(workbook, year=year, basis=basis)
            except ValueError:
                statement = select_statement(workbook)
    amounts: dict[str, Decimal] = dict(statement.amounts) if statement else {}
    if manual_financials:
        for key, value in manual_financials.items():
            if value is not None:
                amounts[key] = Decimal(str(value))
    return statement, amounts


def _compute_ratios_summary(amounts: dict[str, Decimal]) -> list[dict[str, Any]]:
    if not amounts:
        return []
    key_order = (
        "Attr4",
        "Attr23",
        "gross_margin",
        "Attr1",
        "Attr2",
        "Attr3",
        "Attr7",
        "Attr9",
        "Attr10",
        "Attr46",
        "Attr58",
        "working_capital",
        "debt_to_equity",
        "interest_coverage",
        "cash_to_current_liabilities",
    )
    arabic_labels = {
        "Attr1": "العائد على الأصول (ROA)",
        "Attr2": "إجمالي الالتزامات ÷ الأصول",
        "Attr3": "رأس المال العامل ÷ الأصول",
        "Attr4": "نسبة التداول (Current Ratio)",
        "Attr7": "EBIT ÷ الأصول",
        "Attr9": "دوران الأصول (المبيعات ÷ الأصول)",
        "Attr10": "حقوق الملكية ÷ الأصول",
        "Attr23": "هامش صافي الربح",
        "Attr46": "السيولة السريعة (Quick Ratio)",
        "Attr58": "إجمالي التكاليف ÷ المبيعات",
        "working_capital": "رأس المال العامل",
        "debt_to_equity": "المديونية لحقوق الملكية",
        "gross_margin": "هامش مجمل الربح",
        "interest_coverage": "تغطية الفوائد",
        "cash_to_current_liabilities": "النقدية ÷ الالتزامات قصيرة الأجل",
    }
    output = []
    for key in key_order:
        label_en, terms, denominator = FEATURES[key]
        required = terms if denominator is None else (*terms, denominator)
        missing = [f for f in required if f not in amounts]
        zero_den = denominator is not None and amounts.get(denominator) == 0
        val = None
        if not missing and not zero_den:
            num = amounts[terms[0]] - sum((amounts[f] for f in terms[1:]), Decimal(0))
            raw = num if denominator is None else num / amounts[denominator]
            val = round(float(raw), 4)
        output.append({
            "id": key,
            "label_ar": arabic_labels.get(key, label_en),
            "label_en": label_en,
            "value": val,
            "missing": missing,
            "zero_denominator": zero_den,
        })
    return output


def _serialize_cash_rows(rows, months_meta=None) -> list[dict[str, Any]]:
    meta_by_month = {m.month: m for m in (months_meta or ())}
    out = []
    for r in rows:
        meta = meta_by_month.get(r.month)
        out.append({
            "month": r.month.isoformat(),
            "label": r.month.strftime("%Y-%m"),
            "opening": float(r.opening),
            "receipts": float(r.receipts),
            "payments": float(r.payments),
            "closing": float(r.closing),
            "floor": float(r.floor) if r.floor is not None else None,
            "egp_per_usd": float(meta.egp_per_usd) if meta and meta.egp_per_usd is not None else None,
            "opening_debt": float(meta.opening_debt) if meta and meta.opening_debt is not None else None,
            "lines": {k: float(v) for k, v in meta.lines.items()} if meta else {},
        })
    return out


def _matches_market_category(rec: dict[str, Any], category: str) -> bool:
    if category == "all":
        return True
    if category == "egypt":
        regions = rec.get("regions") or []
        countries = [str(c).lower() for c in (rec.get("countries") or [])]
        return "EGY" in regions or any("egypt" in c for c in countries)
    if category == "books":
        pub = (rec.get("publication_type") or "").strip()
        return pub in {"Open textbook", "Book", "Handbook"} or str(rec.get("id", "")).startswith("book-")
    return True


def _economic_snapshot(database: Path, *, limit: int = 8, query: str = "", category: str = "all") -> list[dict[str, Any]]:
    if not database.exists():
        return []
    curated_ids = (
        "eg-cbe-cpi-2026-10",
        "eg-cbe-policy-2026-11",
        "eg-mped-activity-2026",
        "eg-mped-sector-gva-fy2026",
        "eg-oecd-entrepreneurship-environment-2025",
        "eg-wbes-2025",
        "eg-findex-2025",
        "eg-cbe-exchange",
        "eg-ict-bulletin",
    )
    items: list[dict[str, Any]] = []
    seen_docs: set[str] = set()

    def add_record(rec: dict[str, Any]) -> bool:
        doc_id = str(rec.get("document_id") or rec.get("id") or "")
        if not doc_id or doc_id in seen_docs:
            return False
        if not _matches_market_category(rec, category):
            return False
        seen_docs.add(doc_id)
        items.append(rec)
        return len(items) >= limit

    with closing(connect_readonly(database)) as db:
        if query.strip():
            tokens = [t.replace('"', "") for t in searchable(query).split() if t.strip()]
            if tokens:
                fts = " AND ".join(f'"{t}"' for t in tokens[:6])
                if category == "books":
                    rows = db.execute(
                        "SELECT e.payload FROM evidence_fts "
                        "JOIN evidence AS e ON e.rowid = evidence_fts.rowid "
                        "JOIN source_topics AS topic "
                        "ON topic.document_id = e.document_id AND topic.topic = 'type:book-text' "
                        "WHERE evidence_fts MATCH ? "
                        "AND json_extract(e.payload, '$.publication_type') IN ('Open textbook', 'Book', 'Handbook') "
                        "ORDER BY bm25(evidence_fts) LIMIT ?",
                        (fts, limit * 32),
                    ).fetchall()
                else:
                    rows = db.execute(
                        "SELECT e.payload FROM evidence_fts f "
                        "JOIN evidence e ON e.rowid = f.rowid "
                        "WHERE evidence_fts MATCH ? LIMIT ?",
                        (fts, limit * 8),
                    ).fetchall()
            else:
                rows = db.execute(
                    "SELECT payload FROM evidence WHERE json_extract(payload, '$.origin') = 'curated' LIMIT ?",
                    (limit * 4,),
                ).fetchall()
            for (payload,) in rows:
                if add_record(json.loads(payload)):
                    break
        elif category == "books":
            rows = db.execute(
                "SELECT e.payload FROM source_topics AS topic "
                "JOIN evidence AS e ON e.id = ("
                "SELECT MIN(candidate.id) FROM evidence AS candidate "
                "WHERE candidate.document_id = topic.document_id) "
                "WHERE topic.topic = 'type:book-text' "
                "AND json_extract(e.payload, '$.publication_type') IN ('Open textbook', 'Book', 'Handbook') "
                "ORDER BY topic.document_id LIMIT ?",
                (limit,),
            ).fetchall()
            for (payload,) in rows:
                if add_record(json.loads(payload)):
                    break
        else:
            placeholders = ",".join("?" for _ in curated_ids)
            pinned_rows = db.execute(
                f"SELECT payload FROM evidence WHERE id IN ({placeholders})",
                curated_ids,
            ).fetchall()
            by_id = {rec["id"]: rec for (p,) in pinned_rows for rec in [json.loads(p)]}
            for cid in curated_ids:
                if cid in by_id and add_record(by_id[cid]):
                    break
            if len(items) < limit:
                sql = (
                    "SELECT payload FROM evidence WHERE json_extract(payload, '$.origin') = 'curated' AND payload LIKE '%\"EGY\"%' LIMIT ?"
                    if category == "egypt"
                    else "SELECT payload FROM evidence WHERE json_extract(payload, '$.origin') = 'curated' LIMIT ?"
                )
                for (payload,) in db.execute(sql, (limit * 4,)).fetchall():
                    if add_record(json.loads(payload)):
                        break

    return [
        {
            "id": rec.get("id"),
            "title": rec.get("title"),
            "text": rec.get("finding_ar") or rec.get("text", ""),
            "application": rec.get("application_ar") or "",
            "limitation": rec.get("limit_ar") or "",
            "source": rec.get("source"),
            "locator": rec.get("locator"),
            "publisher": rec.get("publisher") or "",
            "published": rec.get("published") or "",
            "year": rec.get("year"),
            "origin": rec.get("origin"),
            "publication_type": rec.get("publication_type"),
            "regions": rec.get("regions") or [],
        }
        for rec in items[:limit]
    ]


def _cash_state(forecast) -> dict[str, Any]:
    status, month = cash_status(forecast)
    lowest = min(forecast.rows, key=lambda row: row.closing)
    return {
        "status": status,
        "first_negative": month.isoformat() if status == "deficit" else None,
        "lowest_cash": float(lowest.closing),
        "lowest_month": lowest.month.isoformat(),
        "positive_months": sum(1 for row in forecast.rows if row.closing >= 0),
    }


def _scenario_risk_comparison(workbook: Workbook, base_rows, scenario_rows, months=None) -> dict[str, Any] | None:
    if not workbook.statements:
        return None
    statement = statement_for_months(workbook, months) if months else None
    if statement is None:
        try:
            statement = select_statement(workbook)
        except ValueError:
            return None

    base_pred = predict_distress(statement.amounts, top_k=5)
    if not base_pred.get("available"):
        return None

    base_in = sum(float(r.receipts) for r in base_rows)
    scen_in = sum(float(r.receipts) for r in scenario_rows)
    base_out = sum(float(r.payments) for r in base_rows)
    scen_out = sum(float(r.payments) for r in scenario_rows)

    delta_in = Decimal(str(round(scen_in - base_in, 2)))
    delta_out = Decimal(str(round(scen_out - base_out, 2)))
    net_cash_delta = delta_in - delta_out

    adjusted = dict(statement.amounts)
    if "sales" in adjusted:
        adjusted["sales"] = max(Decimal(0), adjusted["sales"] + delta_in)
    if "total_sales" in adjusted:
        adjusted["total_sales"] = max(Decimal(0), adjusted["total_sales"] + delta_in)
    if "total_costs" in adjusted:
        adjusted["total_costs"] = max(Decimal(0), adjusted["total_costs"] + delta_out)
    if "net_profit" in adjusted:
        adjusted["net_profit"] = adjusted["net_profit"] + net_cash_delta
    if "ebit" in adjusted:
        adjusted["ebit"] = adjusted["ebit"] + net_cash_delta
    if "cash_balance" in adjusted:
        adjusted["cash_balance"] = max(Decimal(0), adjusted["cash_balance"] + net_cash_delta)
    if "current_assets" in adjusted:
        adjusted["current_assets"] = max(Decimal(0), adjusted["current_assets"] + net_cash_delta)
    if "total_assets" in adjusted:
        adjusted["total_assets"] = max(Decimal(1), adjusted["total_assets"] + net_cash_delta)

    scen_pred = predict_distress(adjusted, top_k=5)
    if not scen_pred.get("available"):
        return None

    return {
        "before": {
            "probability_pct": base_pred["probability_pct"],
            "risk_level": base_pred["risk_level"],
            "risk_label_ar": base_pred["risk_label_ar"],
        },
        "after": {
            "probability_pct": scen_pred["probability_pct"],
            "risk_level": scen_pred["risk_level"],
            "risk_label_ar": scen_pred["risk_label_ar"],
            "top_drivers": scen_pred.get("top_drivers", []),
        },
        "delta_pct_points": round(scen_pred["probability_pct"] - base_pred["probability_pct"], 1),
    }


def build_dashboard_router() -> APIRouter:
    router = APIRouter()

    @router.get("/api/samples")
    def list_samples():
        return {"samples": list(SAMPLES.values())}

    @router.post("/api/samples/load")
    async def load_sample(payload: SampleLoadInput):
        meta = SAMPLES[payload.sample_id]
        path = SAMPLES_DIR / meta["file"]
        if not path.is_file():
            raise HTTPException(404, "ملف الشركة التجريبية غير موجود.")
        workbook, _ = await run_in_threadpool(prepare_upload, path.read_bytes(), "xlsx", meta["file"])
        return {
            "name": meta["name_ar"],
            "file": meta["file"],
            "simulation": workbook.model_dump(mode="json"),
            "summary": {
                "months": len(workbook.months),
                "invoices": len(workbook.invoices),
                "statements": len(workbook.statements),
            },
        }

    @router.post("/api/dashboard/overview")
    async def dashboard_overview(request: Request, payload: DashboardOverviewInput):
        months_meta = None
        months_error = None
        if payload.simulation and payload.simulation.months:
            try:
                months_meta = choose_months(payload.simulation, payload.year, payload.basis)
            except ValueError as exc:
                months_error = str(exc)
        statement, amounts = _amounts_from_inputs(
            payload.simulation, payload.manual_financials, payload.year, payload.basis, months_meta
        )
        profile_dict = payload.profile.model_dump() if payload.profile else None

        prediction = await run_in_threadpool(predict_distress, amounts, top_k=8)
        survival_growth = await run_in_threadpool(
            compute_survival_and_growth, payload.simulation, amounts, profile_dict
        )
        ratios = _compute_ratios_summary(amounts)

        cashflow: dict[str, Any] = {"available": False, "rows": [], "first_below": None, "funding_needed": None}
        if months_meta:
            try:
                floor = Decimal(str(payload.profile.cash_floor)) if (payload.profile and payload.profile.cash_floor is not None) else None
                plan = compare(payload.simulation, [], year=payload.year, basis=payload.basis, floor=floor).base
                cashflow = {
                    "available": True,
                    "year": months_meta[0].month.year,
                    "basis": months_meta[0].basis,
                    "rows": _serialize_cash_rows(plan.rows, months_meta),
                    "first_below": plan.first_below.isoformat() if plan.first_below else None,
                    "funding_needed": float(plan.funding_needed) if plan.funding_needed is not None else None,
                    "ending_cash": float(plan.rows[-1].closing),
                    "total_receipts": round(sum(float(r.receipts) for r in plan.rows), 2),
                    "total_payments": round(sum(float(r.payments) for r in plan.rows), 2),
                    **_cash_state(plan),
                }
            except ValueError as exc:
                cashflow["error"] = str(exc)
        elif months_error:
            cashflow["error"] = months_error

        period = None
        if months_meta:
            year, basis = months_meta[0].month.year, months_meta[0].basis
            period = {
                "year": year,
                "basis": basis,
                "statement_year": statement.period_end.year if statement else None,
                "statement_basis": statement.basis if statement else None,
                "matches": bool(statement and statement.period_end.year == year),
            }

        invoices = []
        if payload.simulation and payload.simulation.invoices:
            invoices = [
                {
                    "invoice_id": inv.invoice_id,
                    "direction": inv.direction,
                    "issue_month": inv.issue_month.isoformat(),
                    "cash_month": inv.cash_month.isoformat(),
                    "currency": inv.currency,
                    "amount_original": float(inv.amount_original),
                    "amount_egp": float(inv.amount_egp),
                }
                for inv in payload.simulation.invoices[:50]
            ]

        statement_summary = None
        if statement or amounts:
            statement_summary = {
                "period_end": statement.period_end.isoformat() if statement else None,
                "basis": statement.basis if statement else "manual",
                "currency": statement.currency if statement else "EGP",
                "amounts": {k: float(v) for k, v in amounts.items()},
            }

        economic_context = await run_in_threadpool(
            _economic_snapshot, request.app.state.library.database, limit=6
        )

        return {
            "prediction": prediction,
            "survival": survival_growth["survival"],
            "growth": survival_growth["growth"],
            "ratios": ratios,
            "cashflow": cashflow,
            "invoices": invoices,
            "statement_summary": statement_summary,
            "period": period,
            "economic_context": economic_context,
        }

    @router.post("/api/simulate")
    async def simulate_scenario(payload: SimulateInput):
        if not payload.simulation.months:
            raise HTTPException(422, "الملف المرفق لا يحتوي على جدول تدفقات نقدية شهري.")
        try:
            ops = [_to_engine_op(op) for op in payload.operations]
            months_meta = choose_months(payload.simulation, payload.year, payload.basis)
            result = compare(
                payload.simulation,
                ops,
                year=payload.year,
                basis=payload.basis,
                floor=payload.floor,
                auto_fund=payload.auto_fund,
            )
        except (ValueError, ValidationError) as exc:
            raise HTTPException(422, str(exc)) from exc

        base_rows = _serialize_cash_rows(result.base.rows, months_meta)
        scen_rows = _serialize_cash_rows(result.scenario.rows, months_meta)
        base_end = float(result.base.rows[-1].closing)
        scen_end = float(result.scenario.rows[-1].closing)
        risk_cmp = await run_in_threadpool(
            _scenario_risk_comparison, payload.simulation, result.base.rows, result.scenario.rows, months_meta
        )
        base_state = _cash_state(result.base)
        scen_state = _cash_state(result.scenario)

        return {
            "base": base_rows,
            "scenario": scen_rows,
            "summary": {
                "year": months_meta[0].month.year,
                "basis": months_meta[0].basis,
                "base_ending_cash": base_end,
                "scenario_ending_cash": scen_end,
                "ending_delta": round(scen_end - base_end, 2),
                "base_first_below": result.base.first_below.isoformat() if result.base.first_below else None,
                "scenario_first_below": result.scenario.first_below.isoformat() if result.scenario.first_below else None,
                "base_funding_needed": float(result.base.funding_needed) if result.base.funding_needed is not None else None,
                "scenario_funding_needed": float(result.scenario.funding_needed) if result.scenario.funding_needed is not None else None,
                "funding_deposit": float(result.funding_deposit),
                "funding_month": result.funding_month.isoformat() if result.funding_month else None,
                "unplanned_installments": [d.isoformat() for d in result.unplanned_installments],
                **{f"base_{key}": value for key, value in base_state.items()},
                **{f"scenario_{key}": value for key, value in scen_state.items()},
            },
            "risk_comparison": risk_cmp,
        }

    @router.get("/api/market")
    async def market_intelligence(
        request: Request,
        q: str = Query(default="", max_length=160),
        category: Literal["all", "egypt", "books"] = Query(default="all"),
        limit: int = Query(default=18, ge=1, le=40),
    ):
        cards = await run_in_threadpool(
            _economic_snapshot, request.app.state.library.database, limit=limit, query=q, category=category
        )
        return {
            "cards": cards,
            "stats": request.app.state.corpus_stats,
        }

    return router
