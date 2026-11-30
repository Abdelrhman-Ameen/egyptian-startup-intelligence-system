# Simulation live tests

The tests upload three synthetic company spreadsheets through FinChat’s workbook endpoint, then send Egyptian Arabic questions through the regular chat endpoint. Each test has an expected route and independently checked output. Questions cover cash calculations, statement ratios, public retrieval, mixed requests, and cases that need clarification.

## Release results

| Set | Correct route | Correct answer |
| --- | ---: | ---: |
| One | 10/10 | 10/10 |
| Two | 10/10 | 10/10 |
| Three | 10/10 | 10/10 |
| Four | 10/10 | 10/10 |

Sets one to three were used to find and verify fixes. Set four was written after those fixes and ran without subsequent code changes. These scores apply to the tested questions. They are not a general accuracy estimate.

Answer credit requires the right route and all expected amounts, dates, ratios, evidence, or clarifications for the case. Missing a requested month or applying the right formula to the wrong set of cash flows fails the answer. The full questions and criteria are in [run.py](run.py).

The Python test suite also passed **147 tests**. Its workbook reconciliation tests compare ending cash, minimum cash, first threshold breach, and the funding gap with **27 expected scenarios** across the three workbooks. The text-only regression checks passed for the split-payment report, related cases with and without the pasted answer table, and an inconsistent installment total. An Edge smoke test verified upload, the calculated response, and workbook removal through the UI.

## Reproduce

With FinChat running, run each set from the repository root. Use the port for your local instance.

```powershell
python tests/simulation_live/run.py --port 8012 --set one --output simulation-one.jsonl
python tests/simulation_live/run.py --port 8012 --set two --output simulation-two.jsonl
python tests/simulation_live/run.py --port 8012 --set three --output simulation-three.jsonl
python tests/simulation_live/run.py --port 8012 --set four --output simulation-four.jsonl
```
