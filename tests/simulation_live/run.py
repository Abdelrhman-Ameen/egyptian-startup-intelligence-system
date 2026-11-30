"""Live API acceptance checks scored separately for route and answer quality."""

import argparse
from dataclasses import dataclass
from decimal import Decimal
import json
from pathlib import Path

import httpx


FIXTURES = Path(__file__).parents[2] / "data/financial-examples/company-financials-python-2026-11-20"


@dataclass(frozen=True)
class Case:
    name: str
    company: str
    question: str
    route: str
    expected: dict


SET_ONE = [
    Case("baseline-b", "B", "على الخطة الموجودة في ملف الشركة لسنة 2026، قولي رصيد ديسمبر وأول شهر تحت حد الأمان وأقل دفعة تمويل تكفي السنة.",
         "simulation", {"closing": "898633.44", "first_below": "2026-01", "funding_needed": "534338.36"}),
    Case("marketing-a", "A", "في توقعات 2026 لو شلنا ١٤ ألف جنيه من التسويق كل شهر بداية من فبراير، رصيد ديسمبر هيفرق قد إيه ويقفل على كام؟",
         "simulation", {"closing": "2397767.81", "delta": "154000.00"}),
    Case("hire-b", "B", "عايز أعين مهندس من مارس 2026 براتب شهري ٢٥ ألف جنيه وأدفع تجهيزاته مرة واحدة في مارس بـ٤٢ ألف. الكاش في ديسمبر والفجوة هيتغيروا إزاي؟",
         "simulation", {"closing": "606633.44", "funding_needed": "623038.86"}),
    Case("customer-c", "C", "في خطة 2026 الشركة قالت إن الفاتورة C-AR-0110 هتتحصّل كلها في مايو بدل مارس. عايز أعرف فرق الكاش في مارس ورصيد ديسمبر.",
         "simulation", {"closing": "6977297.70", "03.delta": "-465960.00"}),
    Case("dollar-a", "A", "لو الدولار غلي بنسبة ٢٠٪ من أبريل 2026، غيّر تحصيلات ومدفوعات الدولار على خطة الشركة وقولي رصيد ديسمبر.",
         "simulation", {"closing": "2106647.45", "delta": "-137120.36"}),
    Case("vendor-b", "B", "الموردين المحليين هيرفعوا أسعار الفواتير اللي هتتعمل من أبريل 2026 بنسبة ١٢٪. خليك على مواعيد الدفع الموجودة في الملف. هيبقى معانا كام في ديسمبر؟",
         "simulation", {"closing": "23032.34", "funding_needed": "1076967.66"}),
    Case("interest-c", "C", "في توقع 2026 سعر قرضنا المتغير زاد ٢ نقطة مئوية في السنة بدءًا من أبريل. سيب جدول أصل الدين زي ما هو واحسب أثره على كاش ديسمبر.",
         "simulation", {"closing": "6973292.70", "delta": "-4005.00"}),
    Case("both-c", "C", "عايز أجرب قرارين مع بعض من أبريل 2026. قلل المدفوعات على التسويق ١٢ ألف جنيه كل شهر وخلّي الدولار يزيد ٢٠٪ في التحصيلات والمدفوعات. نقفل ديسمبر بكام؟",
         "simulation", {"closing": "7826277.44", "delta": "848979.74"}),
    Case("features-b", "B", "من القوائم الفعلية 2025 احسب Attr4 ونسبة صافي الربح للمبيعات Attr23. وريني الاتجاه لو صافي الربح سالب.",
         "features", {"period": "2025-12-31", "Attr4": str(Decimal("5431867.99") / Decimal("1785913.2")),
                      "Attr23": str(Decimal("-354045.21") / Decimal("19875000"))}),
    Case("public-only", "C", "هات معدل تضخم أسعار المستهلكين السنوي اللي سجله البنك الدولي لمصر في 2024.",
         "historical_indicator", {"evidence": "28.27059"}),
]

SET_TWO = [
    Case("split-invoice-a", "A", "في خطة 2026 الفاتورة A-AR-0097 بدل تحصيلها كلها في مارس هيدفع ٢٥ ألف في أبريل و٤٧٥٤٠ جنيه في يونيو. احسب فرق مارس وأبريل ويونيو عن الخطة ورصيد ديسمبر.",
         "simulation", {"closing": "2243767.81", "03.delta": "-72540.00", "04.delta": "-47540.00", "06.delta": "0.00"}),
    Case("apply-funding-b", "B", "على الخطة الحالية لسنة 2026 احسب أقل تمويل يحافظ على حد الأمان وضيفه مرة واحدة في أول شهر محتاجه. بعدها أقفل ديسمبر على كام؟",
         "simulation", {"closing": "1432971.80", "funding_deposit": "534338.36", "funding_needed": "0"}),
    Case("capex-c", "C", "لو اشترينا جهاز بـ٩٠ ألف جنيه واتدفع مرة واحدة في أغسطس 2026 كبند معدات، عايز فرق أغسطس وسبتمبر ورصيد آخر السنة.",
         "simulation", {"closing": "6887297.70", "08.delta": "-90000.00", "09.delta": "-90000.00"}),
    Case("payroll-rent-b", "B", "من يوليو 2026 هحصّل ٥٠ ألف جنيه زيادة كل شهر من العملاء المحليين، والإيجار والمرافق هيزيدوا ٩ آلاف جنيه كل شهر من سبتمبر. شغّل القرارين سوا ووريني كاش ديسمبر.",
         "simulation", {"closing": "1162633.44", "07.delta": "50000.00", "09.delta": "141000.00"}),
    Case("features-change-a", "A", "لو صافي ربح 2025 الفعلي بقى ٨٠٠ ألف جنيه والمبيعات زي ما هي، Attr23 يطلع كام قبل وبعد التعديل؟",
         "features", {"period": "2025-12-31", "Attr23": str(Decimal("800000") / Decimal("8770000")),
                      "Attr23.baseline": str(Decimal("581883.76") / Decimal("8770000"))}),
    Case("working-capital-c", "C", "من قوائم 2025 الفعلية اطلع رأس المال العامل كام جنيه وغطاء الفائدة EBIT على مصروف الفائدة.",
         "features", {"period": "2025-12-31", "working_capital": "3094859.68",
                      "interest_coverage": str(Decimal("2613299.25") / Decimal("137351.28"))}),
    Case("ask-month", "A", "لو خفضنا التسويق ١٧ ألف جنيه شهريًا هينفع نعرف أثره على الكاش من الملف؟",
         "simulation", {"clarification": "شهر"}),
    Case("outside-period-c", "C", "فاتورة C-AR-0110 في الخطة الحالية 2026 بدل مارس هتتحصل في يناير 2027. رصيد ديسمبر هيتغير كام ووضح التحصيل خارج السنة.",
         "simulation", {"closing": "6511337.70", "delta": "-465960.00", "outside": "2027-01"}),
    Case("mixed-c", "C", "قلل التسويق ١٢ ألف جنيه كل شهر من أبريل 2026 واحسب كاش ديسمبر. وبعد ما تحسبها هات تضخم أسعار المستهلكين السنوي في مصر سنة 2024 من البنك الدولي.",
         "simulation_and_retrieval", {"closing": "7085297.70", "evidence": "28.27059"}),
    Case("historical-gdp", "B", "حسب بيانات البنك الدولي، نمو الناتج المحلي الإجمالي الحقيقي في مصر سنة 2023 كان كام؟",
         "historical_indicator", {"evidence": "3.7602805"}),
]


SET_THREE = [
    Case("marketing-percent", "A", "في بلان 2026 شيل ربع مصاريف التسويق من مايو أو بمعنى خصم ٢٥٪ من بند التسويق ابتداء من مايو. كام فرق كاش يوليو ورصيد ديسمبر؟",
         "simulation", {"closing": "2311767.81", "07.delta": "25250"}),
    Case("equipment-later", "B", "هنعين موظف من سبتمبر 2026 مرتبه ١٧٥٠٠ جنيه شهريا والتجهيزات ٣٠ ألف في أكتوبر. عايز فرق سبتمبر وأكتوبر والرصيد آخر السنة.",
         "simulation", {"closing": "798633.44", "09.delta": "-17500", "10.delta": "-65000"}),
    Case("fx-expenses-only", "C", "لو سعر الدولار بقى ٦٠ جنيه بدءا من نوفمبر 2026، عدّل مدفوعات الدولار بس وسيب التحصيل زي ما هو. ديسمبر يبقى كام وفرق نوفمبر قد إيه؟",
         "simulation", {"closing": "6948580.90", "11.delta": "-14118.80"}),
    Case("payroll-percent", "B", "لو خفضنا الرواتب ٥٪ كل شهر من مارس 2026 الكاش في ديسمبر هيقفل على كام والفرق عن الخطة الأصلية قد إيه؟",
         "simulation", {"closing": "1081153.44", "delta": "182520"}),
    Case("asset-what-if", "C", "عايز Attr1 من قوائم 2025 الفعلية لو إجمالي الأصول بقى ٥ مليون جنيه وصافي الربح زي ما هو. اعرض القديم والجديد.",
         "features", {"period": "2025-12-31", "Attr1": str(Decimal("1918859.68") / Decimal("5000000")),
                      "Attr1.baseline": str(Decimal("1918859.68") / Decimal("4638344.37"))}),
    Case("turnover-assets", "A", "في بيانات 2025 الفعلية طلع Attr9 وAttr7 من نفس سنة القوائم.",
         "features", {"period": "2025-12-31", "Attr9": str(Decimal("8770000") / Decimal("3191183.65")),
                      "Attr7": str(Decimal("951292.75") / Decimal("3191183.65"))}),
    Case("supplier-cut", "A", "الموردين المحليين وافقوا على خصم ٥٪ على أسعار الفواتير الجديدة من أكتوبر 2026، وكل فاتورة على تاريخها. الرصيد المتوقع في نهاية ديسمبر يبقى كام؟",
         "simulation", {"closing": "2279648.98", "delta": "35881.17"}),
    Case("wrong-invoice-currency", "A", "في 2026 بدل تحصيل الفاتورة A-AR-0097 كلها مرة واحدة، العميل هيدفع ٢٥ ألف دولار في أبريل و٤٧٥٤٠ دولار في يونيو. احسب من ملف الشركة.",
         "simulation", {"clarification": "EGP"}),
    Case("public-gdp-2022", "B", "سيب ملف الشركة لحظة. كام كان معدل نمو الناتج المحلي الحقيقي في مصر في سنة 2022 عند البنك الدولي؟",
         "historical_indicator", {"evidence": "6.5878456"}),
    Case("capex-and-macro", "A", "لو اشترينا ماكينة بـ١٠٠ ألف جنيه اتدفعت مرة واحدة في أكتوبر 2026، احسب رصيد ديسمبر. وبعد الحساب، هات تضخم أسعار المستهلكين السنوي في مصر 2023 من البنك الدولي.",
         "simulation_and_retrieval", {"closing": "2143767.81", "evidence": "33.884776"}),
]


SET_FOUR = [
    Case("later-full-collection", "A", "في الخطة 2026 العميل هيأخر A-AR-0097 وهيدفع في يونيو بدل مارس. وريني فرق كاش مايو ويونيو ورصيد ديسمبر.",
         "simulation", {"closing": "2243767.81", "05.delta": "-72540", "06.delta": "0"}),
    Case("marketing-and-machine", "B", "في 2026 خفض التسويق ١٠٪ من أكتوبر، ولو اشترينا معدة واتدفعت مرة واحدة بـ٥٠ ألف في ديسمبر. طبق القرارين مع بعض واحسب رصيد ديسمبر.",
         "simulation", {"closing": "861833.44", "delta": "-36800"}),
    Case("lower-fx", "C", "لو الدولار نزل ١٠٪ من مارس 2026 وطبقنا التخفيض على المقبوضات والمدفوعات الدولارية، الكاش في ديسمبر يبقى كام؟",
         "simulation", {"closing": "6571664.72", "delta": "-405632.98"}),
    Case("fractional-rate", "B", "في خطة 2026 قرضنا متغير والفائدة زادت ١٫٢٥ نقطة مئوية من أبريل. احسب كاش ديسمبر والفرق عن الأساس.",
         "simulation", {"closing": "878614.66", "delta": "-20018.78"}),
    Case("unknown-invoice", "A", "في 2026 الفاتورة A-AR-9999 هتتحصل مايو بدل فبراير. احسب أثر النقل على الكاش.",
         "simulation", {"clarification": "الفاتورة"}),
    Case("inventory-zero-ratios", "C", "من القوائم الفعلية لـ2025 احسب Attr3 وAttr40. المخزون الموجود في الملف يتاخد زي ما هو.",
         "features", {"period": "2025-12-31", "Attr3": str((Decimal("4047344.37") - Decimal("952484.69")) /
                                                               Decimal("4638344.37")),
                      "Attr40": str((Decimal("4047344.37") - Decimal("896160")) / Decimal("952484.69"))}),
    Case("liability-what-if", "B", "لو إجمالي الالتزامات بقى ٤ مليون جنيه في القوائم الفعلية 2025، احسب Attr2 قبل وبعد بقيمة الأصول الأصلية.",
         "features", {"period": "2025-12-31", "Attr2": str(Decimal("4000000") / Decimal("8693867.99")),
                      "Attr2.baseline": str(Decimal("3187913.2") / Decimal("8693867.99"))}),
    Case("actual-floor", "A", "من الكاش الفعلي في ملف الشركة 2025 قولي رصيد نهاية يونيو ونهاية السنة وأول شهر تحت حد الأمان ٥٠٠ ألف جنيه وأقل تمويل.",
         "simulation", {"closing": "815173.65", "06.scenario": "472722.5", "first_below": "2025-04",
                        "funding_needed": "89299.90"}),
    Case("saudi-public-cpi", "C", "البنك الدولي سجّل كام تضخم أسعار المستهلكين السنوي في السعودية عام 2023؟",
         "historical_indicator", {"evidence": "2.473912"}),
    Case("market-and-marketing", "A", "قلل مصروف التسويق الشهري ٧ آلاف جنيه من سبتمبر 2026 واحسب رصيد ديسمبر. وبعد ما تحسبها هات نمو الناتج المحلي الحقيقي لمصر في سنة 2024 من البنك الدولي.",
         "simulation_and_retrieval", {"closing": "2271767.81", "evidence": "2.399169"}),
]


def equivalent(actual, expected):
    if actual is None:
        return False
    return abs(Decimal(actual) - Decimal(expected)) < Decimal("0.000000001")


def grade(case, answer):
    route = answer.get("route") == case.route
    if not route:
        return False, False
    expected = case.expected
    facts = answer.get("simulation_result") or {}
    rows = facts.get("months", [])
    feature_values = facts.get("features", {})
    observed = "\n".join(block["text"] for block in answer.get("blocks", []))
    for key, value in expected.items():
        if key == "evidence":
            if value not in observed or not answer.get("sources"):
                return route, False
        elif key == "clarification":
            if observed or value not in answer.get("limitations", ""):
                return route, False
        elif key in {"first_below", "period"}:
            if facts.get(key) != value:
                return route, False
        elif key == "outside":
            if value not in facts.get("outside_horizon", []):
                return route, False
        elif key in {"closing", "delta"}:
            if not rows or not equivalent(rows[-1]["scenario" if key == "closing" else key], value):
                return route, False
        elif key[:2].isdigit():
            month, field = key.split(".", 1)
            if not any(row["month"].endswith("-" + month) and equivalent(row[field], value) for row in rows):
                return route, False
        elif key in {"funding_deposit", "funding_needed"}:
            if not equivalent(facts.get(key), value):
                return route, False
        else:
            feature, _, field = key.partition(".")
            if not equivalent(feature_values.get(feature, {}).get(field or "value"), value):
                return route, False
    return route, True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--set", choices=("one", "two", "three", "four"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cases = {"one": SET_ONE, "two": SET_TWO, "three": SET_THREE, "four": SET_FOUR}[args.set]
    routes = quality = 0
    with httpx.Client(base_url=f"http://127.0.0.1:{args.port}", timeout=55, trust_env=False) as client:
        workbooks = {}
        for name in sorted({case.company for case in cases}):
            file = FIXTURES / f"Company_{name}_Python.xlsx"
            response = client.post("/api/simulation/workbook", content=file.read_bytes(),
                                   headers={"Content-Type": "application/octet-stream"})
            response.raise_for_status()
            workbooks[name] = response.json()["simulation"]
        with args.output.open("w", encoding="utf-8") as output:
            for case in cases:
                response = client.post("/api/chat", json={"question": case.question, "simulation": workbooks[case.company]})
                answer = response.json()
                matched, correct = grade(case, answer)
                routes += matched
                quality += correct
                output.write(json.dumps({"case": case.name, "question": case.question, "expected": case.expected,
                                         "expected_route": case.route, "route_correct": matched, "quality_pass": correct,
                                         "response": answer}, ensure_ascii=False) + "\n")
                output.flush()
                print(case.name, response.status_code, answer.get("route"), matched, correct, flush=True)
    print(f"Routing {routes}/10 | Answer quality {quality}/10")


if __name__ == "__main__":
    main()
