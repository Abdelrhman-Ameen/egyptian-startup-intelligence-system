"""LightGBM distress predictor, SHAP explainability, and cash-based survival/growth metrics."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
import math
from pathlib import Path
from typing import Any
import warnings

import joblib
import numpy as np
import pandas as pd
import shap

from ..simulation.engine import choose_months, compare
from ..simulation.models import Workbook

MODELS_DIR = Path(__file__).resolve().parent / "models"
MODEL_PATH = MODELS_DIR / "lightgbm_1year.pkl"
THRESHOLD_PATH = MODELS_DIR / "lightgbm_1year_threshold.txt"

# Bilingual labels for Polish-dataset ratio columns so SHAP charts read cleanly in Arabic & English.
FEATURE_LABELS: dict[str, tuple[str, str]] = {
    "net_profit_total_assets": ("العائد على الأصول (صافي الربح ÷ الأصول)", "Net profit / Total assets (ROA)"),
    "total_liabilities_total_assets": ("نسبة المديونية (الالتزامات ÷ الأصول)", "Total liabilities / Total assets"),
    "working_capital_total_assets": ("رأس المال العامل ÷ الأصول", "Working capital / Total assets"),
    "current_assets_short_term_liabilities": ("نسبة التداول (الأصول المتداولة ÷ الالتزامات قصيرة الأجل)", "Current ratio"),
    "cash_securities_receivables_minus_short_term_liabilities_over_operating_expenses_minus_depreciation_times_365": ("تغطية السيولة السريعة بالأيام", "Quick liquidity days"),
    "retained_earnings_total_assets": ("الأرباح المحتجزة ÷ الأصول", "Retained earnings / Total assets"),
    "ebit_total_assets": ("ربح التشغيل قبل الفوائد والضرائب ÷ الأصول", "EBIT / Total assets"),
    "book_value_equity_total_liabilities": ("حقوق الملكية ÷ إجمالي الالتزامات", "Equity / Total liabilities"),
    "sales_total_assets": ("معدل دوران الأصول (المبيعات ÷ الأصول)", "Sales / Total assets"),
    "equity_total_assets": ("حقوق الملكية ÷ الأصول", "Equity / Total assets"),
    "gross_profit_extraordinary_items_financial_expenses_total_assets": ("الربح قبل البنود غير العادية ÷ الأصول", "Gross profit + items / Total assets"),
    "gross_profit_short_term_liabilities": ("مجمل الربح ÷ الالتزامات قصيرة الأجل", "Gross profit / Current liabilities"),
    "gross_profit_plus_depreciation_sales": ("مجمل الربح + الإهلاك ÷ المبيعات", "(Gross profit + depr.) / Sales"),
    "gross_profit_plus_interest_total_assets": ("(مجمل الربح + الفوائد) ÷ الأصول", "(Gross profit + interest) / Total assets"),
    "total_liabilities_times_365_over_gross_profit_plus_depreciation": ("أيام سداد الالتزامات من الربح", "Liabilities days over gross profit"),
    "gross_profit_plus_depreciation_total_liabilities": ("تغطية الالتزامات من مجمل الربح", "(Gross profit + depr.) / Liabilities"),
    "total_assets_total_liabilities": ("ملاءة الأصول (الأصول ÷ الالتزامات)", "Total assets / Total liabilities"),
    "gross_profit_total_assets": ("مجمل الربح ÷ الأصول", "Gross profit / Total assets"),
    "gross_profit_sales": ("هامش مجمل الربح", "Gross profit / Sales"),
    "inventory_times_365_sales": ("أيام دوران المخزون (من المبيعات)", "Inventory days (sales)"),
    "operating_profit_total_assets": ("الربح التشغيلي ÷ الأصول", "Operating profit / Total assets"),
    "net_profit_sales": ("هامش صافي الربح (صافي الربح ÷ المبيعات)", "Net profit margin"),
    "gross_profit_3_years_total_assets": ("مجمل ربح 3 سنوات ÷ الأصول", "3Y gross profit / Total assets"),
    "equity_minus_share_capital_total_assets": ("الاحتياطيات والأرباح المحتجزة ÷ الأصول", "(Equity - share capital) / Assets"),
    "net_profit_plus_depreciation_total_liabilities": ("(صافي الربح + الإهلاك) ÷ الالتزامات", "(Net profit + depr.) / Liabilities"),
    "operating_profit_financial_expenses": ("تغطية الفوائد (EBIT ÷ الفائدة)", "Interest coverage (EBIT / Interest)"),
    "working_capital_fixed_assets": ("رأس المال العامل ÷ الأصول الثابتة", "Working capital / Fixed assets"),
    "log_total_assets": ("حجم الأصول (لوغاريتم إجمالي الأصول)", "Company size (log10 total assets)"),
    "total_liabilities_minus_cash_sales": ("صافي الدين ÷ المبيعات", "(Total liabilities - cash) / Sales"),
    "gross_profit_plus_interest_sales": ("(مجمل الربح + الفوائد) ÷ المبيعات", "(Gross profit + interest) / Sales"),
    "current_liabilities_times_365_cost_of_products_sold": ("أيام التزامات الموردين قصيرة الأجل", "Current liabilities days (COGS)"),
    "operating_expenses_short_term_liabilities": ("مصروفات التشغيل ÷ الالتزامات قصيرة الأجل", "Operating expenses / Current liabilities"),
    "operating_expenses_total_liabilities": ("مصروفات التشغيل ÷ إجمالي الالتزامات", "Operating expenses / Total liabilities"),
    "profit_on_sales_total_assets": ("ربح المبيعات ÷ الأصول", "Profit on sales / Total assets"),
    "total_sales_total_assets": ("إجمالي المبيعات ÷ الأصول", "Total sales / Total assets"),
    "constant_capital_total_assets": ("رأس المال الدائم ÷ الأصول", "Constant capital / Total assets"),
    "profit_on_sales_sales": ("هامش ربح المبيعات", "Profit on sales / Sales"),
    "current_assets_minus_inventory_minus_receivables_short_term_liabilities": ("نسبة النقدية الصافية (السيولة الفورية)", "Cash ratio ((CA - inv - rec) / CL)"),
    "total_liabilities_over_operating_profit_plus_depreciation_times_12_over_365": ("مضاعف تغطية الديون السنوي", "Debt payback factor"),
    "operating_profit_sales": ("هامش الربح التشغيلي", "Operating profit / Sales"),
    "receivables_plus_inventory_turnover_days": ("دورة المخزون والتحصيل بالأيام", "Receivables + inventory days"),
    "receivables_times_365_sales": ("متوسط فترة التحصيل بالأيام", "Receivables days (DSO)"),
    "net_profit_inventory": ("صافي الربح ÷ المخزون", "Net profit / Inventory"),
    "current_assets_minus_inventory_short_term_liabilities": ("نسبة السيولة السريعة (Quick Ratio)", "Quick ratio ((CA - inv) / CL)"),
    "inventory_times_365_cost_of_products_sold": ("أيام المخزون (من تكلفة المبيعات)", "Inventory days (COGS)"),
    "ebitda_total_assets": ("EBITDA ÷ الأصول", "EBITDA / Total assets"),
    "ebitda_sales": ("هامش EBITDA", "EBITDA / Sales"),
    "current_assets_total_liabilities": ("الأصول المتداولة ÷ إجمالي الالتزامات", "Current assets / Total liabilities"),
    "short_term_liabilities_total_assets": ("الالتزامات قصيرة الأجل ÷ الأصول", "Short-term liabilities / Total assets"),
    "short_term_liabilities_times_365_cost_of_products_sold": ("أيام الالتزامات قصيرة الأجل (COGS)", "Short-term liabilities days (COGS)"),
    "equity_fixed_assets": ("حقوق الملكية ÷ الأصول الثابتة", "Equity / Fixed assets"),
    "constant_capital_fixed_assets": ("رأس المال الدائم ÷ الأصول الثابتة", "Constant capital / Fixed assets"),
    "working_capital": ("رأس المال العامل (بالقيمة)", "Working capital"),
    "sales_minus_cost_of_products_sold_sales": ("(المبيعات - تكلفة المبيعات) ÷ المبيعات", "Gross margin ((Sales - COGS) / Sales)"),
    "current_assets_minus_inventory_minus_short_term_liabilities_over_sales_minus_gross_profit_minus_depreciation": ("رأس المال العامل السريع ÷ التكاليف", "Quick working capital / Operating base"),
    "total_costs_total_sales": ("إجمالي التكاليف ÷ إجمالي المبيعات", "Total costs / Total sales"),
    "long_term_liabilities_equity": ("الالتزامات طويلة الأجل ÷ حقوق الملكية", "Long-term debt / Equity"),
    "sales_inventory": ("معدل دوران المخزون (المبيعات ÷ المخزون)", "Inventory turnover (Sales / Inventory)"),
    "sales_receivables": ("معدل دوران الذمم المدينة (المبيعات ÷ العملاء)", "Receivables turnover (Sales / Receivables)"),
    "short_term_liabilities_times_365_sales": ("أيام الالتزامات قصيرة الأجل (من المبيعات)", "Short-term liabilities days (Sales)"),
    "sales_short_term_liabilities": ("المبيعات ÷ الالتزامات قصيرة الأجل", "Sales / Short-term liabilities"),
    "sales_fixed_assets": ("المبيعات ÷ الأصول الثابتة", "Sales / Fixed assets"),
}


@dataclass(frozen=True)
class Predictor:
    columns: tuple[str, ...]
    medians: np.ndarray
    classifier: Any
    explainer: Any
    threshold: float


@lru_cache(maxsize=1)
def get_predictor() -> Predictor:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pipeline = joblib.load(MODEL_PATH)
    imputer = pipeline.named_steps["imputer"]
    classifier = pipeline.named_steps["classifier"]
    columns = tuple(str(col) for col in pipeline.feature_names_in_)
    medians = np.asarray(imputer.statistics_, dtype=float)
    threshold = float(THRESHOLD_PATH.read_text(encoding="utf-8").strip())
    explainer = shap.TreeExplainer(classifier)
    return Predictor(
        columns=columns,
        medians=medians,
        classifier=classifier,
        explainer=explainer,
        threshold=threshold,
    )


def _num(amounts: dict[str, Any], key: str) -> float | None:
    value = amounts.get(key)
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def _ratio(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator is None or denominator == 0:
        return None
    result = numerator / denominator
    return result if math.isfinite(result) else None


def statement_to_features(amounts: dict[str, Any] | None) -> tuple[dict[str, float], int]:
    """Compute as many of the 62 LightGBM ratio features as possible from canonical items."""
    if not amounts:
        return {}, 0

    net_profit = _num(amounts, "net_profit")
    sales = _num(amounts, "sales")
    total_sales = _num(amounts, "total_sales")
    if total_sales is None:
        total_sales = sales
    if sales is None:
        sales = total_sales
    total_assets = _num(amounts, "total_assets")
    total_liabilities = _num(amounts, "total_liabilities")
    current_assets = _num(amounts, "current_assets")
    short_term_liab = _num(amounts, "short_term_liabilities")
    ebit = _num(amounts, "ebit")
    equity = _num(amounts, "equity")
    inventory = _num(amounts, "inventory")
    receivables = _num(amounts, "receivables")
    total_costs = _num(amounts, "total_costs")
    cash = _num(amounts, "cash_balance")
    cogs = _num(amounts, "cost_of_sales")
    gross_profit = _num(amounts, "gross_profit")
    if gross_profit is None and sales is not None and cogs is not None:
        gross_profit = sales - cogs
    interest = _num(amounts, "interest_expense")

    working_capital = (
        current_assets - short_term_liab
        if current_assets is not None and short_term_liab is not None
        else None
    )
    fixed_assets = (
        total_assets - current_assets
        if total_assets is not None and current_assets is not None and total_assets > current_assets
        else None
    )
    long_term_liab = (
        total_liabilities - short_term_liab
        if total_liabilities is not None and short_term_liab is not None and total_liabilities >= short_term_liab
        else None
    )
    constant_capital = (
        equity + long_term_liab
        if equity is not None and long_term_liab is not None
        else None
    )

    computed: dict[str, float | None] = {
        "net_profit_total_assets": _ratio(net_profit, total_assets),
        "total_liabilities_total_assets": _ratio(total_liabilities, total_assets),
        "working_capital_total_assets": _ratio(working_capital, total_assets),
        "current_assets_short_term_liabilities": _ratio(current_assets, short_term_liab),
        "ebit_total_assets": _ratio(ebit, total_assets),
        "book_value_equity_total_liabilities": _ratio(equity, total_liabilities),
        "sales_total_assets": _ratio(sales, total_assets),
        "equity_total_assets": _ratio(equity, total_assets),
        "gross_profit_short_term_liabilities": _ratio(gross_profit, short_term_liab),
        "gross_profit_plus_interest_total_assets": (
            _ratio(gross_profit + interest, total_assets)
            if gross_profit is not None and interest is not None
            else None
        ),
        "total_assets_total_liabilities": _ratio(total_assets, total_liabilities),
        "gross_profit_total_assets": _ratio(gross_profit, total_assets),
        "gross_profit_sales": _ratio(gross_profit, sales),
        "inventory_times_365_sales": _ratio(inventory * 365.0, sales) if inventory is not None else None,
        "operating_profit_total_assets": _ratio(ebit, total_assets),
        "net_profit_sales": _ratio(net_profit, sales),
        "operating_profit_financial_expenses": _ratio(ebit, interest),
        "working_capital_fixed_assets": _ratio(working_capital, fixed_assets),
        "log_total_assets": math.log10(total_assets) if total_assets is not None and total_assets > 0 else None,
        "total_liabilities_minus_cash_sales": (
            _ratio(total_liabilities - cash, sales)
            if total_liabilities is not None and cash is not None
            else None
        ),
        "gross_profit_plus_interest_sales": (
            _ratio(gross_profit + interest, sales)
            if gross_profit is not None and interest is not None
            else None
        ),
        "current_liabilities_times_365_cost_of_products_sold": (
            _ratio(short_term_liab * 365.0, cogs) if short_term_liab is not None else None
        ),
        "total_sales_total_assets": _ratio(total_sales, total_assets),
        "constant_capital_total_assets": _ratio(constant_capital, total_assets),
        "current_assets_minus_inventory_minus_receivables_short_term_liabilities": (
            _ratio(current_assets - inventory - receivables, short_term_liab)
            if current_assets is not None and inventory is not None and receivables is not None
            else None
        ),
        "operating_profit_sales": _ratio(ebit, sales),
        "receivables_plus_inventory_turnover_days": (
            _ratio((receivables + inventory) * 365.0, sales)
            if receivables is not None and inventory is not None
            else None
        ),
        "receivables_times_365_sales": _ratio(receivables * 365.0, sales) if receivables is not None else None,
        "net_profit_inventory": _ratio(net_profit, inventory),
        "current_assets_minus_inventory_short_term_liabilities": (
            _ratio(current_assets - inventory, short_term_liab)
            if current_assets is not None and inventory is not None
            else None
        ),
        "inventory_times_365_cost_of_products_sold": (
            _ratio(inventory * 365.0, cogs) if inventory is not None else None
        ),
        "current_assets_total_liabilities": _ratio(current_assets, total_liabilities),
        "short_term_liabilities_total_assets": _ratio(short_term_liab, total_assets),
        "short_term_liabilities_times_365_cost_of_products_sold": (
            _ratio(short_term_liab * 365.0, cogs) if short_term_liab is not None else None
        ),
        "equity_fixed_assets": _ratio(equity, fixed_assets),
        "constant_capital_fixed_assets": _ratio(constant_capital, fixed_assets),
        "working_capital": working_capital,
        "sales_minus_cost_of_products_sold_sales": (
            _ratio(sales - cogs, sales) if sales is not None and cogs is not None else None
        ),
        "total_costs_total_sales": _ratio(total_costs, total_sales),
        "long_term_liabilities_equity": _ratio(long_term_liab, equity),
        "sales_inventory": _ratio(sales, inventory),
        "sales_receivables": _ratio(sales, receivables),
        "short_term_liabilities_times_365_sales": (
            _ratio(short_term_liab * 365.0, sales) if short_term_liab is not None else None
        ),
        "sales_short_term_liabilities": _ratio(sales, short_term_liab),
        "sales_fixed_assets": _ratio(sales, fixed_assets),
    }

    clean = {k: float(v) for k, v in computed.items() if v is not None and math.isfinite(v)}
    return clean, len(clean)


def _risk_band(probability: float, threshold: float) -> tuple[str, str, str]:
    if probability < 0.25:
        return "low", "منخفض", "Low Risk"
    if probability < threshold:
        return "moderate", "متوسط", "Moderate Risk"
    if probability < 0.70:
        return "elevated", "مرتفع", "Elevated Risk"
    return "high", "مرتفع جدًا", "High Risk"


def predict_distress(amounts: dict[str, Any] | None, *, top_k: int = 8) -> dict[str, Any]:
    """Run LightGBM 1-year distress prediction + SHAP explainability."""
    predictor = get_predictor()
    computed, computed_count = statement_to_features(amounts)
    total_features = len(predictor.columns)

    if computed_count < 3:
        return {
            "available": False,
            "reason": "ارفع قائمة مالية أو أدخل بيانات الأصول والمبيعات وصافي الربح لحساب مؤشر المخاطر بالذكاء الاصطناعي.",
            "computed_features": computed_count,
            "total_features": total_features,
            "threshold": predictor.threshold,
        }

    raw_values = np.array([computed.get(col, np.nan) for col in predictor.columns], dtype=float)
    imputed_values = np.where(np.isnan(raw_values), predictor.medians, raw_values)
    frame = pd.DataFrame([imputed_values], columns=list(predictor.columns))

    probability = float(predictor.classifier.predict_proba(frame)[0, 1])
    shap_raw = predictor.explainer.shap_values(frame)
    if isinstance(shap_raw, list):
        shap_vec = np.asarray(shap_raw[1][0], dtype=float)
    else:
        arr = np.asarray(shap_raw, dtype=float)
        shap_vec = arr[0] if arr.ndim == 2 else arr.reshape(-1)

    band, label_ar, label_en = _risk_band(probability, predictor.threshold)
    drivers = []
    for idx, col in enumerate(predictor.columns):
        sval = float(shap_vec[idx])
        is_computed = col in computed
        ar_name, en_name = FEATURE_LABELS.get(col, (col, col))
        drivers.append({
            "feature": col,
            "label_ar": ar_name,
            "label_en": en_name,
            "value": round(float(imputed_values[idx]), 4),
            "shap_value": round(sval, 4),
            "abs_shap": abs(sval),
            "direction": "increases_risk" if sval >= 0 else "reduces_risk",
            "computed": is_computed,
        })

    # Prioritize computed features first when ranking SHAP drivers so explanations reflect actual user inputs.
    drivers.sort(key=lambda item: (item["computed"], item["abs_shap"]), reverse=True)
    top_drivers = [{k: v for k, v in item.items() if k != "abs_shap"} for item in drivers[:top_k]]

    return {
        "available": True,
        "model_name": "LightGBM 1-Year Distress",
        "probability": round(probability, 4),
        "probability_pct": round(probability * 100.0, 1),
        "threshold": predictor.threshold,
        "at_risk": probability >= predictor.threshold,
        "risk_level": band,
        "risk_label_ar": label_ar,
        "risk_label_en": label_en,
        "computed_features": computed_count,
        "total_features": total_features,
        "coverage_pct": round((computed_count / total_features) * 100.0, 1),
        "top_drivers": top_drivers,
        "computed_ratios": {k: round(v, 4) for k, v in computed.items()},
    }


def compute_survival_and_growth(
    workbook: Workbook | None,
    amounts: dict[str, Any] | None,
    profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute Runway Survival and Growth Health indicators from cash schedule + statements."""
    survival: dict[str, Any] = {
        "available": False,
        "score": None,
        "status": "unavailable",
        "status_ar": "غير متاح",
        "runway_months": None,
        "horizon_months": 0,
        "first_below_floor": None,
        "funding_needed": None,
        "min_closing_cash": None,
        "notes_ar": [],
    }
    growth: dict[str, Any] = {
        "available": False,
        "score": None,
        "status": "unavailable",
        "status_ar": "غير متاح",
        "revenue_growth_pct": None,
        "net_margin_pct": None,
        "gross_margin_pct": None,
        "roa_pct": None,
        "asset_turnover": None,
        "notes_ar": [],
    }

    # --- 1. Cash Runway Survival ---
    if workbook and workbook.months:
        try:
            plan = compare(workbook, []).base
            rows = plan.rows
            horizon = len(rows)
            runway = 0
            for row in rows:
                if row.closing <= 0:
                    break
                runway += 1
            min_closing = min(float(row.closing) for row in rows)
            ending_closing = float(rows[-1].closing)
            funding_needed = float(plan.funding_needed) if plan.funding_needed is not None else 0.0
            first_below = plan.first_below.isoformat() if plan.first_below else None

            score = 45.0
            score += min(35.0, (runway / max(1, horizon)) * 35.0)
            if first_below is None:
                score += 20.0
            elif funding_needed > 0:
                score -= min(25.0, (funding_needed / max(1.0, abs(float(rows[0].opening)) + 1.0)) * 15.0)
            if ending_closing > float(rows[0].opening):
                score += 5.0
            score = max(0.0, min(100.0, round(score, 1)))

            if score >= 75:
                status, status_ar = "healthy", "مستقر"
            elif score >= 45:
                status, status_ar = "watch", "تحت المراقبة"
            else:
                status, status_ar = "critical", "ضغط سيولة"

            notes = []
            if first_below:
                notes.append(f"أول شهر ينزل فيه الرصيد تحت حد الأمان: {first_below}.")
            else:
                notes.append(f"الرصيد النقدي يغطي كامل أفق التوقع ({horizon} شهر) دون كسر حد الأمان.")
            if funding_needed > 0:
                notes.append(f"التمويل المطلوب لتغطية العجز: {funding_needed:,.0f} ج.م.")

            survival.update({
                "available": True,
                "score": score,
                "status": status,
                "status_ar": status_ar,
                "runway_months": runway,
                "horizon_months": horizon,
                "first_below_floor": first_below,
                "funding_needed": round(funding_needed, 2),
                "min_closing_cash": round(min_closing, 2),
                "ending_cash": round(ending_closing, 2),
                "notes_ar": notes,
            })

            # Receipt trend from cash inflows across horizon
            if len(rows) >= 2:
                first_in = float(rows[0].receipts)
                last_in = float(rows[-1].receipts)
                if first_in > 0:
                    growth["revenue_growth_pct"] = round(((last_in - first_in) / first_in) * 100.0, 1)
        except ValueError:
            pass

    # --- 2. Financial Ratios Adjustment for Survival & Growth ---
    if amounts:
        sales = _num(amounts, "sales") or _num(amounts, "total_sales")
        net_profit = _num(amounts, "net_profit")
        gross_profit = _num(amounts, "gross_profit")
        cogs = _num(amounts, "cost_of_sales")
        if gross_profit is None and sales is not None and cogs is not None:
            gross_profit = sales - cogs
        total_assets = _num(amounts, "total_assets")
        current_assets = _num(amounts, "current_assets")
        short_term_liab = _num(amounts, "short_term_liabilities")

        current_ratio = _ratio(current_assets, short_term_liab)
        if not survival["available"] and current_ratio is not None:
            score = max(10.0, min(95.0, current_ratio * 35.0))
            survival.update({
                "available": True,
                "score": round(score, 1),
                "status": "healthy" if score >= 70 else ("watch" if score >= 45 else "critical"),
                "status_ar": "مستقر" if score >= 70 else ("تحت المراقبة" if score >= 45 else "ضغط سيولة"),
                "notes_ar": [f"تقدير مبدئي مبني على نسبة التداول ({current_ratio:.2f}x) لعدم وجود جدول كاش شهري."],
            })

        net_margin = _ratio(net_profit, sales)
        gross_margin = _ratio(gross_profit, sales)
        roa = _ratio(net_profit, total_assets)
        asset_turn = _ratio(sales, total_assets)

        g_score = 50.0
        g_signals = 0
        g_notes: list[str] = []
        if net_margin is not None:
            g_signals += 1
            nm_pct = net_margin * 100.0
            growth["net_margin_pct"] = round(nm_pct, 1)
            g_score += max(-20.0, min(20.0, nm_pct * 0.8))
            g_notes.append(f"هامش صافي الربح: {nm_pct:.1f}%.")
        if gross_margin is not None:
            g_signals += 1
            gm_pct = gross_margin * 100.0
            growth["gross_margin_pct"] = round(gm_pct, 1)
            g_score += max(-10.0, min(15.0, (gm_pct - 25.0) * 0.4))
        if roa is not None:
            g_signals += 1
            roa_pct = roa * 100.0
            growth["roa_pct"] = round(roa_pct, 1)
            g_score += max(-10.0, min(10.0, roa_pct * 0.5))
        if asset_turn is not None:
            g_signals += 1
            growth["asset_turnover"] = round(asset_turn, 2)
            g_score += max(-5.0, min(10.0, (asset_turn - 0.8) * 10.0))
        if growth["revenue_growth_pct"] is not None:
            g_signals += 1
            rev_g = growth["revenue_growth_pct"]
            g_score += max(-15.0, min(15.0, rev_g * 0.35))
            g_notes.append(f"تغير التحصيل النقدي خلال الخطة: {rev_g:+.1f}%.")

        if g_signals > 0:
            g_score = max(0.0, min(100.0, round(g_score, 1)))
            if g_score >= 70:
                g_status, g_ar = "strong", "نمو قوي"
            elif g_score >= 45:
                g_status, g_ar = "moderate", "نمو متوازن"
            else:
                g_status, g_ar = "constrained", "نمو محدود"
            growth.update({
                "available": True,
                "score": g_score,
                "status": g_status,
                "status_ar": g_ar,
                "notes_ar": g_notes,
            })

    if profile and profile.get("fx_exposure") == "high":
        survival["notes_ar"].append("تنبيه البروفايل: تعرض مرتفع للعملة الأجنبية يتطلب اختبار حساسية الدولار.")

    return {"survival": survival, "growth": growth}
