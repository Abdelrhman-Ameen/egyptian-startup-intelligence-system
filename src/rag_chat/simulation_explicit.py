"""Read financial operations whose labels, amounts and dates are explicit."""

import re

from .planner import COMPOUND_QUESTION, collect_amounts
from .web_search import public_research_query


MONTHS = {
    name: index for index, name in enumerate((
        "يناير", "فبراير", "مارس", "ابريل", "مايو", "يونيو", "يوليو", "اغسطس", "سبتمبر", "اكتوبر", "نوفمبر", "ديسمبر"
    ), 1)
}
MONTH = "|".join(MONTHS)
START = re.compile(rf"\b(?:من|بدءا من|ابتداء من|بدايه من)\s+(?:شهر\s+)?({MONTH})\b")
YEAR = re.compile(r"\b20\d{2}\b")
CLAUSES = re.compile(r"[،؟\n]+|[.,](?!\d)|\s+و(?=(?:خلي|قلل|زود|ارفع|خفض|ضيف|اجل)\b)")
DECREASE = re.compile(r"خفض|خصم|شلنا|شيل|قلل|ينزل|نزل|ناقص|وفّر|قص|وفر")
INCREASE = re.compile(r"زاد|زياد|يزيد|ارفع|رفع|زود|غلي|ضيف")
CHANGE = re.compile(r"بدل|لو\s+|خفض|قلل|تعيين|هعين|اعين|فاتوره|زياد|غلي|ارفع|رفع|اعاد|اشترينا|اشتري|زود|ضيف|هنعين|نوظف|اوظف")
PUBLIC_OPEN = re.compile(r"^\s*(?:هات|دور|ابحث|شوف|حسب بيانات|وفقا لبيانات|ابعتلي)")
COMPANY_SCOPE = re.compile(r"ملف|الخطه|خطتنا|قوائم|شركتي|كاشي|حسابي|رصيدي|مدفوعاتي|تحصيلي")
PUBLIC_SUBJECT = re.compile(r"التضخم|تضخم|الناتج المحلي|البنك الدولي|البنك المركزي|احصا|market report|central bank|inflation")
STATEMENT_FIELDS = {
    "net_profit": r"صافي (?:ال)?ربح(?:ي|نا)?",
    "sales": r"(?:اجمالي )?المبيعات",
    "total_assets": r"(?:اجمالي الاصول|الاصول الاجماليه)",
    "total_liabilities": r"اجمالي (?:الالتزامات|الخصوم)",
    "current_assets": r"الاصول المتداوله",
    "short_term_liabilities": r"(?:الالتزامات|الخصوم) قصيره الاجل",
    "equity": r"حقوق الملكيه",
    "cash_balance": r"رصيد النقد(?:يه)?|النقد وما يعادله",
    "interest_expense": r"مصروف الفا[ئي]ده",
}
CASH = re.compile(r"كاش|رصيد|سيوله|تمويل|مدفوعات|تحصيل|مقبوضات")
INVOICE = re.compile(r"\b[A-Z][A-Z0-9]*-(?:AR|AP)-[A-Z0-9-]+\b", re.I)
METRICS = {
    "Attr4": r"نسبه التداول|current ratio",
    "Attr23": r"صافي الربح (?:ل|على|علي)المبيعات|هامش صافي الربح|صافي الربح (?:على|علي|الى) المبيعات|net (?:profit )?margin",
    "Attr46": r"السيوله السريعه|quick ratio",
    "Attr2": r"الالتزامات (?:على|علي|الى) الاصول|debt.to.assets",
    "Attr1": r"العائد على الاصول|العائد علي الاصول|\broa\b",
    "working_capital": r"راس المال العامل|working capital",
    "debt_to_equity": r"الالتزامات (?:على|علي|الى) حقوق الملكيه|debt.to.equity",
    "gross_margin": r"هامش مجمل الربح|gross margin",
    "interest_coverage": r"غطاء الفا[ئي]ده|تغطيه الفا[ئي]ده|interest coverage",
}


def amount_refs(text, quotes):
    references = []
    for _, amount in collect_amounts(INVOICE.sub("", text), []):
        if YEAR.fullmatch(amount.literal):
            continue
        for index, quote in enumerate(quotes, 1):
            if quote["turn"] == 1 and quote["value"] == amount.value and quote["currency"] == amount.currency:
                if amount.percent == (quote["unit"] == "percent"):
                    references.append(index)
                    break
    return references


def single_value(text, quotes):
    refs = amount_refs(text, quotes)
    return refs[0] if len(refs) == 1 else None


def time_basis(text):
    return ("actual" if re.search(r"فعلي|حقيقي|actual", text, re.I) else
            "forecast" if re.search(r"توقعات|توقع|forecast", text, re.I) else None)


def split_public(text):
    for divider in COMPOUND_QUESTION.finditer(text):
        public = text[divider.end():].strip()
        if re.search(r"^(?:هات|دور|ابحث|شوف|find|look up|search)\b", public, re.I) and public_research_query(public):
            return text[:divider.start()].strip(), public
    return text, ""


def is_public_only(text):
    return not COMPANY_SCOPE.search(text) and (
        bool(PUBLIC_OPEN.search(text) and PUBLIC_SUBJECT.search(text))
        or bool(re.search(r"\b(?:كان كام|امتي|كام كان|نشر)\b", text) and PUBLIC_SUBJECT.search(text))
    )


def requested_metrics(text):
    requested = [f"Attr{item}" for item in re.findall(r"(?<![A-Za-z0-9])attr\s*(1|2|3|4|7|9|10|23|40|46|51|58|63)\b", text, re.I)]
    requested += [key for key, pattern in METRICS.items() if re.search(pattern, text, re.I)]
    return list(dict.fromkeys(requested))


def _features(text, quotes):
    requested = requested_metrics(text)
    if not requested and not re.search(r"(?:نسب|ميزات|خصائص).{0,20}(?:بولند|بولندا|poland)|poland.{0,15}(?:features|ratios)", text, re.I):
        return None
    if PUBLIC_OPEN.search(text) and not re.search(r"الملف|ملف|قوائم|شرك", text):
        return None
    changes = {}
    if CHANGE.search(text):
        for field, label in STATEMENT_FIELDS.items():
            replacement = re.search(rf"(?:{label})\b[^،.؟]{{0,34}}\b(?:بقي|اصبح|وصل|يبقي)\s+(\d[\d,.]*\s*(?:مليون|الاف|الف)?\s*(?:جنيه)?)", text)
            if replacement:
                ref = single_value(replacement[1], quotes)
                if ref is None:
                    return None
                changes[field] = ref
    if not changes and re.search(r"\bلو\b.{0,50}\b(?:بقي|اصبح|زيدنا|خفضنا|زودنا)\b", text):
        return None
    return {"intent": "features", "metric_ids": requested, "statement_changes": changes}


def _invoice(text, quotes):
    found = INVOICE.findall(text)
    if len(set(found)) != 1 or not re.search(r"بدل|اتاجل|تاجيل|قسم|هيدفع|هتتحصل|هتقبض|تحصيلها|ادفع", text):
        return None
    tail = text[text.lower().find(found[0].lower()) + len(found[0]):]
    clauses = re.split(r"[.؟،]", tail)
    legs = []
    for clause in clauses:
        for match in re.finditer(rf"(?P<amount>\d[\d,.]*\s*(?:مليون|الاف|الف)?\s*(?:جنيه|دولار)?)"
                                 rf"\s+في\s+(?:شهر\s+)?(?P<month>{MONTH})\b(?:\s+(?P<year>20\d{{2}}))?", clause):
            ref = single_value(match["amount"], quotes)
            if ref:
                legs.append({"month": MONTHS[match["month"]], "year": int(match["year"]) if match["year"] else None, "amount": ref})
    if not legs:
        target = re.search(rf"(?:هيتحصل|هتتحصل|هيدفع|هتدفع|هتقبض|هيدخل|(?:تاخير|تاجيل|انقل)\b[^.؟،]{{0,18}})"
                           rf"\s*(?:كلها\s+|كله\s+)?(?:في|الي|ل)\s*(?:شهر\s+)?({MONTH})\b(?:\s+(20\d{{2}}))?", tail)
        if not target:
            return None
        legs.append({"month": MONTHS[target[1]], "year": int(target[2]) if target[2] else None})
    return {"kind": "invoice", "invoice_id": found[0].upper(), "legs": legs}


def _line_action(clause, quotes, common_start):
    if not CHANGE.search(clause) and not INCREASE.search(clause) and not DECREASE.search(clause):
        return None
    start = START.search(clause)
    month = MONTHS[start[1]] if start else common_start
    direction = "decrease" if DECREASE.search(clause) else "increase"
    kind = None
    line = None
    if "تسويق" in clause:
        kind = "marketing"
    elif re.search(r"اعين|هعين|هنعين|عينت|تعيين|نوظف|اوظف", clause):
        kind = "hire"
    elif "الدولار" in clause or "سعر الصرف" in clause:
        if not (INCREASE.search(clause) or DECREASE.search(clause) or re.search(r"سعر.*جنيه", clause)):
            return None
        kind = "fx"
    elif re.search(r"مورد", clause) and re.search(r"السعر|الاسعار|اسعار|غلي|يزيد", clause):
        kind = "supplier_price"
    elif ("قرض" in clause or re.search(r"الفا[ئي]ده", clause)) and re.search(r"مئوي|٪|%", clause):
        kind = "interest"
    elif re.search(r"اشترينا|اشتري|شراء", clause) and re.search(r"جهاز|معده|معدات|تجهيزات|ماكينه", clause):
        kind, line = "expense", "capex"
    elif re.search(r"ايجار|مرافق", clause):
        kind, line = "expense", "rent_and_utilities"
    elif re.search(r"مرتبات|رواتب|اجور", clause):
        kind, line = "expense", "payroll"
    elif re.search(r"تحصيل|مقبوضات|هحصل|احصل|هقبض|اقبض", clause) and re.search(r"محلي|عميل|عملاء", clause):
        kind = "receipts"
    if kind is None:
        return None
    refs = amount_refs(clause, quotes)
    equipment = None
    equipment_month = None
    if kind == "hire" and len(refs) == 2 and re.search(r"تجهيز|معدات", clause):
        equipment = refs.pop()
        where = re.search(rf"(?:تجهيز|معدات).{{0,33}}\bفي\s+({MONTH})\b", clause)
        equipment_month = MONTHS[where[1]] if where else None
    if kind == "expense" and line == "capex" and month is None:
        where = re.search(rf"\bفي\s+({MONTH})\b", clause)
        month = MONTHS[where[1]] if where else None
    if len(refs) != 1:
        return None
    value = refs[0]
    unit = quotes[value - 1]["unit"]
    if kind == "fx" and unit == "amount":
        unit = "rate"
    exposure = "both"
    if kind == "fx" and not ("تحصيل" in clause and "مدفوعات" in clause):
        if re.search(r"المقبوضات بس|التحصيل بس", clause):
            exposure = "income"
        elif re.search(r"المدفوعات بس|المصاريف بس", clause):
            exposure = "expenses"
    return {"kind": kind, "month": month, "value": value, "unit": unit, "direction": direction, "line": line,
            "equipment": equipment, "equipment_month": equipment_month, "exposure": exposure,
            "recurring": not (line == "capex" or re.search(r"مره واحده|دفعه واحده", clause))}


def explicit_request(text, quotes):
    question, public = split_public(text)
    date = YEAR.search(question)
    scope = {"year": int(date[0]) if date else None, "basis": time_basis(question)}
    if statement := _features(question, quotes):
        return {**statement, **scope}
    if PUBLIC_OPEN.search(question) and not public:
        return None
    starts = {MONTHS[name] for name in START.findall(question)}
    common_start = next(iter(starts)) if len(starts) == 1 else None
    actions = []
    if invoice := _invoice(question, quotes):
        actions.append(invoice)
    else:
        for clause in CLAUSES.split(question):
            if action := _line_action(clause, quotes, common_start):
                actions.append(action)
    exchange = [action for action in actions if action["kind"] == "fx"]
    if len(exchange) == 1:
        if re.search(r"(?:المدفوعات|مدفوعات الدولار|المصاريف) بس|سيب التحصيل", question):
            exchange[0]["exposure"] = "expenses"
        elif re.search(r"(?:التحصيل|تحصيل الدولار|المقبوضات) بس|سيب المدفوعات", question):
            exchange[0]["exposure"] = "income"
    if len(actions) < 2 and re.search(r"قرارين|الاتنين سوا|تغييرين|القرارين مع بعض", question):
        return None
    if not actions and (not CASH.search(question) or (CHANGE.search(question) and "تمويل" not in question)):
        return None
    if not actions and not re.search(r"الخطه|الرصيد|رصيد|محتاج تمويل|حد الامان|اقل تمويل", question):
        return None
    if not actions and re.search(r"اضر|غلي|خفض|قلل|لو\s+|فاتوره|هعين|اعين|اشتري|ارفع|زود", question):
        return None
    auto_fund = bool(re.search(r"(?:تمويل|حد الامان).{0,65}(?:ضيفه|ادخله|حطه|طبقه)", question))
    floor_match = re.search(r"حد الامان(?: عندي| يبقي)?\s+(\d[\d,.]*\s*(?:مليون|الاف|الف)?\s*(?:جنيه)?)", question)
    floor = single_value(floor_match[1], quotes) if floor_match else None
    return {"intent": "mixed" if public else "simulation", "actions": actions, "auto_fund": auto_fund,
            "floor": floor, "public_question": public, **scope}
