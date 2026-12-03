# Simulation live tests

The tests upload three synthetic company spreadsheets through FinChat’s workbook endpoint, then send Egyptian Arabic questions through the regular chat endpoint. Each test has an expected route and independently checked output. Questions cover cash calculations, statement ratios, public retrieval, mixed requests, and cases that need clarification.

## Integration acceptance suite

The suite has 50 cases. [run.py](run.py) defines 40 chat cases and their expected routes and answers. [integration.py](integration.py) adds six alternate Excel layouts, a CSV statement what-if, a CSV cash-flow scenario, file rejection checks, and a financing follow-up. Each alternate layout must produce the same source values and scenario totals.

Answer credit requires the right route and all expected amounts, dates, ratios, evidence, or clarifications for the case. The suite exercises public retrieval against the local index. Run `python -m pytest -q` separately for the code-level tests.

The December 3, 2026 run passed 50/50 with local Qwen 3.5 9B and the prepared knowledge base. Three ratio queries failed on the first run because basic statement lookup intercepted them. Giving recognized ratios priority fixed all three. The Python suite passed 186 tests.

## Reproduce

With FinChat running and its local knowledge base prepared, run the suite from the repository root. Use the port for your instance. The command exits with a nonzero status when a case fails.

```powershell
python tests/simulation_live/integration.py --port 8012 --output .local/finchat-acceptance.jsonl
```

Run one of the original groups on its own to investigate a failure.

```powershell
python tests/simulation_live/run.py --port 8012 --set one --output simulation-one.jsonl
python tests/simulation_live/run.py --port 8012 --set two --output simulation-two.jsonl
python tests/simulation_live/run.py --port 8012 --set three --output simulation-three.jsonl
python tests/simulation_live/run.py --port 8012 --set four --output simulation-four.jsonl
```
