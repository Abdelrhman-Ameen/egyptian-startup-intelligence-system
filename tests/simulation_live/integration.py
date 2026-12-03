"""Run ten file and conversation workflows in addition to the 40 simulation cases."""

import argparse
import json
from pathlib import Path

import httpx

from run import FIXTURES, SET_FOUR, SET_ONE, SET_THREE, SET_TWO, grade


UPLOAD = "/api/simulation/workbook"
CHAT = "/api/chat"
LAYOUTS = FIXTURES.parent / "excel-import-fixtures-2026-11-20"
STATEMENT_CSV = ("period_start,period_end,basis,currency,unit_multiplier,net_profit,sales,total_costs\n"
                 "2025-01-01,2025-12-31,actual,EGP,1000,20,100,80\n").encode()
CASH_CSV = ("month;basis;opening_cash;receipts;payments;marketing\n"
            "2026-01;forecast;100000;30000;40000;5000\n"
            "2026-02;forecast;90000;40000;35000;6000\n").encode("utf-8-sig")


def post(client, path, **kwargs):
    response = client.post(path, **kwargs)
    response.raise_for_status()
    return response.json()


def upload(client, name, content):
    suffix = Path(name).suffix.lstrip(".")
    mime = "text/csv" if suffix == "csv" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    result = post(client, UPLOAD, params={"format": suffix, "filename": name}, headers={"Content-Type": mime}, content=content)
    book, review = result["simulation"], result["review"]
    if review:
        periods = {}
        mappings = {}
        for sheet in review["statements"]:
            for period in sheet["periods"]:
                periods[period["id"]] = {"currency": period["currency"] or "EGP", "scale": period["scale"] or 1}
            for item in sheet["items"]:
                exact = [option["field"] for option in item["suggestions"] if option["method"] == "exact_alias"]
                if len(exact) == 1:
                    mappings[item["id"]] = exact[0]
        confirmed = post(client, UPLOAD + "/confirm", json={"analysis": review, "periods": periods,
                                                            "mappings": mappings, "reviewed": True})
        book["statements"] = confirmed["statements"]
    return book


def ask(client, question, book=None, context=None):
    payload = {"question": question, **(context or {})}
    if book is not None:
        payload["simulation"] = book
    return post(client, CHAT, json=payload)


def check_layout(client, path):
    book = upload(client, path.name, path.read_bytes())
    values = ask(client, "من الملف كام صافي الربح وإجمالي الأصول الفعلي في 2025؟", book)
    simulated = ask(client, "قلل مصاريف التسويق 4,000 جنيه كل شهر من مارس 2026، وزود المرتبات 2,500 جنيه كل شهر من أغسطس 2026. احسب رصيد ديسمبر من الملف.", book)
    facts = simulated.get("simulation_result", {}).get("months", [])
    assert values["route"] == "statement" and not values["sources"], values
    assert values["simulation_result"]["amounts"] == {"net_profit": "581883.76", "total_assets": "3191183.65"}, values
    assert simulated["route"] == "simulation" and len(facts) == 12, simulated
    assert facts[-1]["base"] == "2243767.81" and facts[-1]["scenario"] == "2271267.81", simulated
    assert [row["delta"] for row in facts[:3]] == ["0.00", "0.00", "4000.00"], simulated


def check_statement_csv(client):
    book = upload(client, "income_statement.csv", STATEMENT_CSV)
    observed = ask(client, "من ملف CSV كام صافي الربح وإجمالي التكاليف في 2025؟", book)
    adjusted = ask(client, "من ملف CSV لو المبيعات زادت 10٪، كام صافي الربح وإجمالي التكاليف في 2025؟", book)
    assert observed["simulation_result"]["amounts"] == {"net_profit": "20000", "total_costs": "80000"}, observed
    assert adjusted["simulation_result"]["amounts"] == {"sales": "110000.00", "net_profit": "30000.00", "total_costs": "80000"}, adjusted
    assert ask(client, "من ملف CSV كام صافي الربح وإجمالي التكاليف في 2025؟", book)["simulation_result"] == observed["simulation_result"]


def check_cash_csv(client):
    book = upload(client, "monthly_cash.csv", CASH_CSV)
    answer = ask(client, "قلل مصاريف التسويق 20٪ من يناير 2026 من ملف CSV. احسب رصيد الكاش آخر شهر.", book)
    assert answer["route"] == "simulation", answer
    rows = answer["simulation_result"]["months"]
    assert [(r["base"], r["scenario"], r["receipts"], r["payments"]) for r in rows] == [
        ("90000.00", "91000.00", "30000.00", "39000.00"),
        ("95000.00", "97200.00", "40000.00", "33800.00"),
    ], answer


def check_input_errors(client):
    for suffix, mime, body, code in [
        ("pdf", "application/pdf", b"pdf data", 415),
        ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", b"invalid workbook", 422),
        ("csv", "text/csv", CASH_CSV.replace(b"90000;40000", b"80000;40000"), 422),
    ]:
        response = client.post(UPLOAD, params={"format": suffix, "filename": f"inputs.{suffix}"},
                               headers={"Content-Type": mime}, content=body)
        assert response.status_code == code, response.text


def check_financing_followup(client):
    first = ask(client, "شركتي بتكبر ومش بتحقق أرباح لسه. عندي استثمار ٥ مليون جنيه مقابل ٢٥٪ من الشركة. أقبل العرض ولا أستنى؟")
    assert first["status"] == "partial" and "المصاريف" in first["context_update"]["pending_clarification"], first
    second = ask(client, "المصاريف الشهرية ٣٨٠ ألف جنيه، والإيرادات الشهرية ٣٠٠ ألف جنيه، والسيولة ٦٠٠ ألف جنيه.",
                 context=first["context_update"])
    text = " ".join(item["text"] for item in second["blocks"])
    assert second["status"] == "answered" and not second["context_update"]["pending_clarification"], second
    assert all(value in text for value in ("80,000", "7.5 شهر", "20,000,000", "15,000,000")), second
    assert not second["sources"] and not second.get("web_search"), second


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    layouts = sorted(LAYOUTS.glob("*.xlsx"))
    if len(layouts) != 6:
        raise RuntimeError(f"Expected six alternative layouts, found {len(layouts)}")
    cases = SET_ONE + SET_TWO + SET_THREE + SET_FOUR
    passed = total = 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with (httpx.Client(base_url=f"http://127.0.0.1:{args.port}", timeout=55, trust_env=False) as client,
          args.output.open("w", encoding="utf-8") as log):
        def record(name, ok, detail=None):
            nonlocal passed, total
            total += 1
            passed += ok
            print(f"{'PASS' if ok else 'FAIL'} {name}", flush=True)
            log.write(json.dumps({"case": name, "passed": ok, "detail": detail}, ensure_ascii=False) + "\n")
            log.flush()

        workbooks = {name: upload(client, file.name, file.read_bytes()) for name in "ABC"
                     for file in [FIXTURES / f"Company_{name}_Python.xlsx"]}
        for case in cases:
            try:
                result = ask(client, case.question, workbooks[case.company])
                _, ok = grade(case, result)
                record(case.name, ok, None if ok else result)
            except (httpx.HTTPError, KeyError, ValueError, ArithmeticError) as error:
                record(case.name, False, str(error))

        extra = [(path.stem, lambda path=path: check_layout(client, path)) for path in layouts]
        extra.extend((test.__name__, lambda test=test: test(client)) for test in
                     (check_statement_csv, check_cash_csv, check_input_errors, check_financing_followup))
        for name, check in extra:
            try:
                check()
                record(name, True)
            except (AssertionError, httpx.HTTPError, KeyError, ValueError, ArithmeticError) as error:
                record(name, False, str(error))
    print(f"{passed}/{total} passed")
    return 0 if passed == total == 50 else 1


if __name__ == "__main__":
    raise SystemExit(main())
