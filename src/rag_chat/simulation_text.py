"""Calculate cash impacts from the figures in a conversation."""

from dataclasses import dataclass
from decimal import Decimal
import re

from ..simulation.models import money
from .cash_plan import NUMBER, fmt, normalize
from .financial_scenarios import ScenarioResult, source_quotes
from .planner import CADENCES, collect_amounts
from .simulation_explicit import CLAUSES, MONTH, YEAR, split_public


@dataclass(frozen=True)
class CashLine:
    title: str
    pattern: str
    sign: int = -1


LINES = (
    CashLine("مصاريف التسويق", r"تسويق|اعلانات"),
    CashLine("الإيجار", r"ايجار"),
    CashLine("المرتبات", r"مرتبات|رواتب|اجر"),
    CashLine("مدفوعات المورد", r"مورد|مدفوعات للمورد"),
    CashLine("مصاريف التشغيل", r"مصاريف التشغيل|تكاليف التشغيل"),
    CashLine("التحصيل", r"تحصيل|مقبوضات", 1),
)
DECREASE = re.compile(r"خفض|قلل|شلنا|قص|نزل|هاقلل")
INCREASE = re.compile(r"زود|زاد|زياد|ارفع|ارتفع|رفع|يزيد|هيزيد|غلي")
HIRING = re.compile(r"ه?عين(?:ا|ت)?\b|(?:ه|هن)?[ان]عين|نوظف|او?ظف|تعيين")
EQUIPMENT = re.compile(r"تجهيز|هجهز|معدات|ماكينه|معده")
ONE_OFF = re.compile(r"مره واحده|دفعه واحده|وقت التعيين|اول شهر")
HYPOTHETICAL = re.compile(r"\b(?:لو|افترض|في حاله|عايز اجرب)\b|هقلل|هنقلل|هنزود|هعين|هنعين")
CASH = re.compile(r"كاش|سيوله|تدفق|رصيد|مدفوعات|تحصيل|وفر|كلف")
MONTHLY = re.compile(r"شهري|كل شهر|في الشهر|بالشهر")
OTHER_PERIOD = re.compile(r"اسبوعي|سنويا|يومي|كل (?:اسبوع|سنه|يوم)")
HORIZON = re.compile(r"\b(?:لمده|علي مدار|خلال)\s+(\d+)\s+(?:شهر|شهور|اشهر)\b")
RATE = re.compile(r"سعر (?:الدولار|الصرف)|الدولار (?:زاد|هيزيد|نزل|غلي|اتغير|بقي)")
NUMBER_PAIR = re.compile(r"\bمن\s+([^،؟;]+?)\s+(?:الي\s+|لحد\s+|ل\s*)(?=\d)")
NEW_LEVEL = re.compile(r"\b(?:بقي|بقت|اصبح|اصبحت|هتبقي|هيبقي|وصلت?)\s+(?:الي\s+|ل\s*)?(?=\d)")
RATIO = re.compile(r"نقط(?:ه|تين|تين مئويتين| مئوي)|%|٪")
SCOPE_BREAK = re.compile(r"\s+(?=(?:و?لو|و?افترض)\s)|\s+و(?=(?:هن|ه)?(?:زود|قلل|خفض|عين|ضيف))")
CASH_LEVEL_BREAK = re.compile(
    r"\s+و\s*(?=(?:التحصيل|المقبوضات|المدفوعات|بحصل|بقبض|بصرف|بدفع|اجمالي المصاريف|رصيد)\b)"
)
WANTS_CLOSING = re.compile(
    r"(?:رصيد|الكاش اخر (?:الشهر|الفتره))(?:\s+اخر (?:الشهر|الفتره))?"
    r"\s+(?:هيقفل علي|هيبقي|يبقي|بقي|كام|بعد التغيير)|الكاش\s+(?:هيقفل علي|هيبقي|يبقي)\b"
)
WANTS_NET = re.compile(r"(?:صافي (?:الكاش|التدفق)).{0,28}(?:كام|هيبقي|يبقي|بعد التغيير)")
CLOSING = CashLine("رصيد آخر الشهر قبل التغيير", r"رصيد اخر الشهر قبل التغيير|رصيد نهايه الشهر قبل التغيير")
NET = CashLine("صافي التدفق الشهري قبل التغيير", r"صافي التدفق الشهري|صافي الكاش الشهري")
OPENING = CashLine("رصيد أول الشهر", r"رصيد (?:البدايه|اول الشهر)|رصيد افتتاحي")
RECEIPTS = CashLine("تحصيل الشهر", r"التحصيل|المقبوضات|بحصل|بقبض")
PAYMENTS = CashLine("مدفوعات الشهر", r"المدفوعات|بصرف|بدفع|اجمالي المصاريف")
TOTAL_EXPENSES = CashLine("إجمالي المصاريف", r"مصاريف|مصروفات|تكاليف|بصرف")
SALARY = CashLine("المرتب الشهري", r"المرتب الشهري")
SETUP = CashLine("تكلفة التجهيزات", r"تكلفه التجهيزات")
LOAN = CashLine("رصيد القرض", r"رصيد القرض|رصيد الدين|قرض رصيده")
RUNWAY_REQUEST = re.compile(
    r"خطر|(?:وضعي|الوضع) المالي|(?:السيوله|الكاش|الرصيد)\s+(?:بيكفي|هيكفي|هتكفي|يكفيني|تكفي)|"
    r"(?:يكفي|هتكفي|نفاد|يصمد|نصمد).{0,30}(?:شهر|قد ايه|لحد امتي)|"
    r"(?:الشركه|المشروع)\s+(?:تستمر|يستمر)|(?:نفاد|ينفد|يخلص)\s+(?:السيوله|الكاش|الرصيد)"
)
RUNWAY_LABELS = {
    "income": r"(?:ايراد|مبيعات|تحصيل|مقبوضات|الدخل|دخلي|دخلنا|بتدخل|بيدخل|بدخل|تدخل|يدخل|بتخش|بيخش|بحصل|بقبض)\w*",
    "cost": r"(?:مصاريف|مصروفات|مدفوعات|تكاليف|بصرف|بدفع|بتصرف|بتدفع)\w*",
    "balance": r"(?:سيوله|رصيد(?:ي|نا)?|كاش|نقديه)\b",
}
RUNWAY_PERIODS = {"day": ("يوميًا", "يوم"), "week": ("أسبوعيًا", "أسبوع"),
                  "month": ("شهريًا", "شهر"), "year": ("سنويًا", "سنة")}
RUNWAY_CURRENCIES = {"EGP": "جنيه", "USD": "دولار", "EUR": "يورو", "AED": "درهم", "SAR": "ريال"}
EQUITY_OFFER = re.compile(
    rf"(?:استثمار|تمويل|مستثمر|استثمر)[^.!؟?\n]{{0,45}}?"
    rf"(?P<capital>{NUMBER}\s*(?:(?:الف|الاف|مليون|ملايين|مليار)\s*)?[^.!؟?\n]{{0,22}}?)"
    rf"\s*(?:مقابل|قصاد|نظير)\s*(?P<stake>حصه\s*)?(?P<ownership>{NUMBER})\s*(?:[%٪]|في الميه|بالمئه)"
)
OWNERSHIP_TERMS = re.compile(r"\s*(?:ملكيه|من (?:اسهم |ملكيه |راس مال )?(?:الشركه|المشروع|شركتي|شركتنا))\b")
OFFER_DECISION = re.compile(r"اقبل|قبول العرض|استني|ارفض|رفض العرض|رايك في العرض|العرض ده مناسب|اقيم العرض")


@dataclass(frozen=True)
class TextScenario(ScenarioResult):
    missing: str = ""


def _amounts(text):
    return [amount for _, amount in collect_amounts(text, [])
            if not YEAR.fullmatch(amount.literal) and not amount.time_unit and not amount.installment_count]


def _cash_amount_roles(amounts):
    candidates = {role: [] for role in RUNWAY_LABELS}
    for amount in amounts:
        prefix, _, suffix = amount.context.partition(amount.literal)
        labels = [(match.end(), role) for role, pattern in RUNWAY_LABELS.items()
                  for match in re.finditer(pattern, prefix)]
        role = max(labels)[1] if labels else next(
            (role for role, pattern in RUNWAY_LABELS.items() if re.match(rf"\s*(?:ال)?{pattern}", suffix)), ""
        )
        if role:
            total = bool(re.search(r"اجمالي|المجموع|شهري", prefix) or amount.cadence == "month")
            candidates[role].append((amount, total))
    roles = {}
    for role, values in candidates.items():
        amounts_for_role = [amount for amount, total in values if total] if len(values) > 1 else [a for a, _ in values]
        if len({(a.value, a.currency) for a in amounts_for_role}) == 1:
            roles[role] = amounts_for_role[0]
    return roles


def assess_investment_offer(question):
    """Compare an explicit equity offer with the company's current cash position."""
    text, _ = split_public(normalize(question))
    offer = EQUITY_OFFER.search(text)
    if not offer or not OFFER_DECISION.search(text):
        return None
    if not offer["stake"] and not OWNERSHIP_TERMS.match(text[offer.end():]):
        return None
    capital = _amounts(offer["capital"])
    ownership = Decimal(offer["ownership"].replace(",", ""))
    if len(capital) != 1 or capital[0].percent or capital[0].value <= 0 or not 0 < ownership < 100:
        return None
    investment = capital[0]
    unit = " " + RUNWAY_CURRENCIES[investment.currency] if investment.currency else ""
    post_money = investment.value * 100 / ownership
    valuation = (f"لو الـ{fmt(investment.value)}{unit} كلها هتدخل حساب الشركة مقابل حصة {fmt(ownership)}٪ بعد الصفقة، "
                 f"التقييم الضمني {fmt(post_money)}{unit} بعد الاستثمار و{fmt(post_money - investment.value)}{unit} قبله.")

    operating_data = text[:offer.start()] + "\n" + text[offer.end():]
    roles = _cash_amount_roles(a for a in _amounts(operating_data) if a.value >= 0 and not a.percent)
    missing = [("income", "الإيراد الشهري قبل المصاريف"), ("cost", "إجمالي المصاريف الشهرية"),
               ("balance", "السيولة المتاحة دلوقتي")]
    if labels := [label for role, label in missing if role not in roles]:
        return TextScenario(valuation, "investment_offer", f"كام {' و'.join(labels)}؟")

    expenses = roles["cost"]
    revenue = roles["income"]
    cash = roles["balance"]
    if len({a.currency for a in (investment, revenue, expenses, cash) if a.currency}) > 1:
        return TextScenario(valuation, "investment_offer", "كام التحصيل والمصاريف والسيولة بعملة عرض الاستثمار؟")
    if any((a.cadence and a.cadence != "month") or OTHER_PERIOD.search(a.context) for a in (revenue, expenses)):
        return TextScenario(valuation, "investment_offer", "كام التحصيل والمصاريف شهريًا عشان نقارنهم؟")
    if not unit and (currency := revenue.currency or expenses.currency or cash.currency):
        unit = " " + RUNWAY_CURRENCIES[currency]

    burn = expenses.value - revenue.value
    if burn > 0:
        operating = (f"لو الإيراد بيتحصّل والمصاريف بتتدفع في نفس الشهر، العجز {fmt(burn)}{unit} شهريًا. "
                     f"السيولة الحالية تكفي حوالي {fmt(cash.value / burn)} شهر لو التحصيل والمصاريف فضلوا ثابتين.")
        decision = ("لو التعادل النقدي قريب وعندك وقت للتفاوض قبل ضغط السيولة، قارن العرض بنسبة ملكية أقل. "
                    "لو التحصيل ممكن يتأخر أو خطة النمو هتزود الحرق قبل التعادل، قارن تكلفة بيع الحصة بمخاطر الانتظار.")
    else:
        operating = "على الأرقام الحالية، التحصيل بيغطي المصاريف. حدّد تكلفة خطة النمو قبل ما تقارنها بالحصة اللي هتبيعها."
        decision = "قارن أثر التمويل على خطة النمو ومدة تنفيذها مع أثر بيع الحصة على الملكية والتحكم."
    terms = "اطلب عرض مكتوب يوضح مبلغ الكاش اللي هيدخل الشركة، توقيت الدخول، وحقوق المستثمر في التصويت وعند البيع."
    return TextScenario(f"{operating}\n\n{valuation}\n\n{decision} {terms}", "investment_offer")


def assess_cash_runway(question):
    """Assess the stated cash balance against labeled receipts and expenses."""
    text, _ = split_public(normalize(question))
    if not RUNWAY_REQUEST.search(text) or re.search(r"\b(?:بدل|سيناريو|فاتوره|صافي الربح)\b", text):
        return None
    amounts = _amounts(text)
    if len(amounts) != len(RUNWAY_LABELS) or any(amount.percent or amount.value < 0 for amount in amounts):
        return None
    roles = _cash_amount_roles(amounts)
    if roles.keys() != RUNWAY_LABELS.keys():
        return None

    currencies = {amount.currency for amount in amounts if amount.currency}
    if len(currencies) > 1:
        return TextScenario("", "runway", "كام قيمة التحصيل والمصاريف والسيولة بنفس العملة؟")
    unit = " " + RUNWAY_CURRENCIES[next(iter(currencies))] if currencies else ""
    cadences = {period for period, pattern in CADENCES.items() if re.search(rf"\b(?:{pattern})\b", text, re.I)}
    if MONTHLY.search(text):
        cadences.add("month")
    if len(cadences) != 1:
        return TextScenario("", "runway", "التحصيل والمصاريف لنفس الفترة؟ شهرية ولا لفترة تانية؟")
    period, duration_unit = RUNWAY_PERIODS[cadences.pop()]
    income, costs, balance = (roles[key].value for key in ("income", "cost", "balance"))
    gap = costs - income
    basis = "الحسبة بتفترض إن الإيراد بيتحصّل والمصاريف بتتدفع في نفس الفترة، وإن المعدل ثابت."
    if gap <= 0:
        text = ("التحصيل بيغطي المصاريف بالضبط." if gap == 0 else
                f"عندك فائض نقدي {fmt(-gap)}{unit} {period}.")
        return TextScenario(text + " بالمعدل ده مفيش نفاد للسيولة بسبب مصاريف التشغيل. " + basis, "runway")

    text = (f"فيه ضغط على السيولة. المصاريف أعلى من التحصيل بـ {fmt(gap)}{unit} {period}. "
            f"السيولة {fmt(balance)}{unit} ÷ العجز {fmt(gap)}{unit} تكفي حوالي {fmt(balance / gap)} {duration_unit}.")
    if re.search(r"قرار|خطوه|اتصرف|اعمل ايه|احسن الوضع|تستمر|يستمر", normalize(question)):
        text += (f" عشان توقف استهلاك السيولة، محتاج تحسّن صافي التدفق بـ {fmt(gap)}{unit} {period}. "
                 "ابدأ بالفواتير اللي ممكن تحصّلها بدري، وراجع المصاريف اللي تقدر تخفضها أو تأجلها. "
                 "احسب أثر كل قرار على الكاش بعد تكلفته، وراجع مواعيد الالتزامات اللي لازم تتدفع قبل التحصيل.")
    return TextScenario(f"{text} {basis}", "runway")


def _find_level(parts, line):
    levels = set()
    for part in (piece for clause in parts for piece in CASH_LEVEL_BREAK.split(clause)):
        if not re.search(line.pattern, part) or DECREASE.search(part) or INCREASE.search(part):
            continue
        if HIRING.search(part) or RATE.search(part) or NEW_LEVEL.search(part) or re.search(r"\bبدل\b", part):
            continue
        values = [item.value for item in _amounts(part) if not item.percent and item.currency in {"", "EGP"}]
        if len(values) == 1:
            levels.add(values[0])
    return next(iter(levels)) if len(levels) == 1 else None


def _missing(label, prompt, text=""):
    return TextScenario(text, "cash_impact", prompt, label)


def _change(part, context):
    down = bool(DECREASE.search(part))
    replacing = bool(re.search(r"\bبدل\b", part))
    new_level = bool(NEW_LEVEL.search(part))
    if not down and not INCREASE.search(part) and not replacing and not new_level:
        return None
    targets = [line for line in LINES if re.search(line.pattern, part)]
    if not targets and re.search(TOTAL_EXPENSES.pattern, part):
        targets = [TOTAL_EXPENSES]
    if len(targets) != 1:
        return None
    line = targets[0]
    amounts = _amounts(part)
    if any(amount.currency not in {"", "EGP"} for amount in amounts):
        return TextScenario("", "cash_impact", f"هتحسب تغيير {line.title} بالجنيه على سعر صرف كام؟")
    rates = [amount.value for amount in amounts if amount.percent]
    amounts = [amount.value for amount in amounts if not amount.percent]
    direction = -1 if down else 1
    if len(rates) == 1 and len(amounts) <= 1:
        baseline = amounts[0] if amounts else _find_level(context, line)
        if baseline is None:
            return _missing(line.title, f"{line.title} قبل التغيير كام جنيه لنفس الفترة؟")
        amount = money(baseline * rates[0] / 100)
    elif not rates and len(amounts) == 1 and new_level and not replacing:
        baseline = _find_level(context, line)
        if baseline is None:
            return _missing(line.title, f"{line.title} قبل التغيير كام جنيه لنفس الفترة؟")
        return line.sign * (amounts[0] - baseline)
    elif not rates and len(amounts) == 1:
        amount = amounts[0]
    elif not rates and len(amounts) == 2 and NUMBER_PAIR.search(part):
        before, after = amounts
        return line.sign * (after - before)
    elif not rates and len(amounts) == 2 and replacing:
        after, before = amounts
        return line.sign * (after - before)
    elif replacing:
        return None
    else:
        supplied = _find_level(context, CashLine("", rf"مبلغ تغيير {re.escape(normalize(line.title))}"))
        if supplied is None:
            return _missing(f"مبلغ تغيير {line.title}", f"التغيير في {line.title} قيمته كام جنيه؟")
        amount = supplied
    if amount < 0 or (down and rates and rates[0] > 100):
        return TextScenario("", "cash_impact", f"ممكن تراجع مبلغ أو نسبة تغيير {line.title}؟")
    return line.sign * direction * amount


def _fx_impact(text, pieces):
    changes = [part for part in pieces if RATE.search(part) and NUMBER_PAIR.search(part)]
    if len(changes) != 1:
        return None
    pair = NUMBER_PAIR.search(changes[0])
    old_rate = _amounts(pair[1])
    new_rate = _amounts(changes[0][pair.end():])
    if len(old_rate) != 1 or not new_rate or any(
        rate.value <= 0 or rate.percent or rate.currency not in {"", "EGP"} for rate in (old_rate[0], new_rate[0])
    ):
        return None
    usd_net = Decimal(0)
    flows = 0
    for part in pieces:
        for amount in _amounts(part):
            if amount.currency != "USD" or amount.percent:
                continue
            before = amount.context.partition(amount.literal)[0]
            receipt = re.search(r"تحصيل|مقبوضات|بقبض|اقبض|هقبض|دخل", before)
            payment = re.search(r"مدفوعات|تكلف|مصاريف|بدفع|هدفع|ادفع|اشتراك", before)
            if not receipt and not payment:
                continue
            usd_net += amount.value if receipt and (not payment or receipt.end() > payment.end()) else -amount.value
            flows += 1
    if not flows:
        return _missing("usd_flow", "اكتب المبلغ بالدولار لنفس الفترة ووضح ده تحصيل ولا مبلغ بتدفعه؟")
    return money(usd_net * (new_rate[0].value - old_rate[0].value))


def _interest_impact(text, pieces):
    if not (DECREASE.search(text) or INCREASE.search(text)):
        return None
    points = [quote.value for quote in source_quotes(text, text) if quote.unit == "percentage points"]
    if not points and re.search(r"\bنقطتين\s+مئوي", text):
        points = [Decimal(2)]
    if len(points) != 1:
        return None
    balance = _find_level(pieces, LOAN)
    if balance is None:
        return _missing(LOAN.title, "رصيد القرض المتغير اللي هتتحسب عليه الفايدة كام جنيه؟")
    rate_change = points[0] / 100
    direction = 1 if DECREASE.search(text) else -1
    return money(direction * balance * rate_change / 12)


def simulate_cash_impact(question):
    text, _ = split_public(normalize(question))
    if not HYPOTHETICAL.search(text) or not CASH.search(text):
        return None
    # Existing cash timelines handle changes tied to named months or invoice dates.
    if re.search(rf"\b(?:{MONTH})\b|فاتوره|افلاس|نقطه التعادل|قبل الضريبه|بعد الضريبه", text):
        return None
    interest = bool(re.search(r"قرض|الفا[ئي]ده", text) and RATIO.search(text))
    if not interest and OTHER_PERIOD.search(text) and MONTHLY.search(text):
        return TextScenario("", "cash_impact", "أنهي مبالغ شهرية وأنهي مبالغ لفترة تانية؟")

    pieces = [
        part.strip() for clause in CLAUSES.split(text)
        for part in SCOPE_BREAK.split(clause) if part.strip()
    ]
    changes = []
    priority = None
    equipment = Decimal(0)
    hiring = any(HIRING.search(part) for part in pieces)
    exchange = bool(RATE.search(text))
    if interest or exchange:
        # The detailed FX range and multi-period loan tools handle these cases.
        if (exchange and not NUMBER_PAIR.search(text)) or (interest and not MONTHLY.search(text)
                                                        and not re.search(r"الشهر|شهريا", text)):
            return None
        if interest and exchange:
            return None
        special = _interest_impact(text, pieces) if interest else _fx_impact(text, pieces)
        if special is None or isinstance(special, TextScenario):
            return special
        changes.append(special)
    for part in pieces:
        if HIRING.search(part):
            salary_part, equipment_part = part, ""
            if tail := EQUIPMENT.search(part):
                salary_part, equipment_part = part[:tail.start()], part[tail.start():]
            charges = _amounts(salary_part)
            salary = charges[0].value if len(charges) == 1 and not charges[0].percent and charges[0].currency in {"", "EGP"} else None
            if salary is None and not charges:
                salary = _find_level(pieces, SALARY)
            if salary is None or salary < 0:
                return _missing(SALARY.title, "مرتب الموظف كام جنيه في الشهر؟")
            changes.append(-salary)
            part = equipment_part
        if hiring and EQUIPMENT.search(part):
            costs = _amounts(part)
            if not costs and _find_level(pieces, SETUP) is not None:
                continue
            if len(costs) != 1 or costs[0].percent or costs[0].currency not in {"", "EGP"}:
                return _missing(SETUP.title, "تكلفة التجهيزات مرة واحدة كام جنيه؟")
            equipment += costs[0].value
            continue
        if RATE.search(part) or (interest and re.search(r"قرض|الفا[ئي]ده", part)):
            continue
        change = _change(part, pieces)
        if isinstance(change, TextScenario):
            priority = priority or change
        elif change is not None:
            changes.append(change)
    if priority:
        return priority
    if not changes:
        return None

    cadence = " شهريًا" if hiring or MONTHLY.search(text) else " لنفس فترة المبالغ اللي ذكرتها"
    delta = sum(changes, Decimal(0))
    direction = "يزيد" if delta > 0 else "يقل"
    impact = (f"الكاش {direction} {fmt(abs(delta))} جنيه{cadence}." if delta else "الكاش ثابت بعد التغييرات دي.")
    first_month = bool(equipment and ONE_OFF.search(text) and re.search(r"وقت التعيين|اول شهر", text))
    if equipment:
        impact += f" وفي شهر دفع التجهيزات، اطرح كمان {fmt(equipment)} جنيه مرة واحدة."
        if first_month:
            impact += f" الأثر الصافي في أول شهر {fmt(delta - equipment)} جنيه مقارنة بالخطة الأصلية."
    if horizon := HORIZON.search(text):
        if cadence == " شهريًا" and not equipment:
            impact += f" الأثر خلال {horizon[1]} شهور {fmt(delta * int(horizon[1]))} جنيه مقارنة بالخطة الأصلية."

    output = NET if WANTS_NET.search(text) else CLOSING if WANTS_CLOSING.search(text) else None
    if output:
        base = _find_level(pieces, output)
        if base is None:
            net = _find_level(pieces, NET)
            receipts, payments = (_find_level(pieces, line) for line in (RECEIPTS, PAYMENTS))
            if net is None and receipts is not None and payments is not None:
                net = receipts - payments
            if output == NET:
                base = net
            elif net is not None and (opening := _find_level(pieces, OPENING)) is not None:
                base = opening + net
        if base is None:
            return _missing(output.title, f"{output.title} كان كام جنيه؟", impact)
        applied = delta - equipment if first_month else delta
        impact += f" {output.title} كان {fmt(base)} جنيه، وبعد التغيير يبقى {fmt(base + applied)} جنيه."
    if interest:
        impact += " الحسبة بتفترض إن رصيد القرض ثابت خلال الشهر."
    return TextScenario(f"{impact} باقي البنود على نفس الخطة.", "cash_impact")


def resume_cash_impact(current, previous, pending):
    if not pending or len(current.split()) > 10 or len(_amounts(normalize(current))) != 1:
        return ""
    if re.search(r"[؟?]|\b(?:احسب|عايز|لو|دور)\b", normalize(current)):
        return ""
    for parent in reversed(previous):
        result = simulate_cash_impact(parent)
        if result and result.missing and result.followup == pending:
            addition = current if result.missing == "usd_flow" else f"{result.missing} {current}"
            return f"{parent}\n{addition}" if len(parent) + len(addition) < 900 else ""
    return ""


def extend_cash_impact(current, previous):
    text = normalize(current)
    if not previous or not _amounts(text):
        return ""
    if not re.search(r"كمان|مع التغيير اللي فات|فوق ده", text):
        return ""
    if not (DECREASE.search(text) or INCREASE.search(text) or HIRING.search(text)):
        return ""
    parent = previous[-1]
    if len(parent) + len(current) < 900 and (result := simulate_cash_impact(parent)) and not result.followup:
        combined = f"{parent}\n{current}"
        if simulate_cash_impact(combined):
            return combined
    return ""
