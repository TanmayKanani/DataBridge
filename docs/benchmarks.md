[DataBridge](../README.md) / Verification

# Local benchmark and test coverage

The benchmark asks two questions. Does reconciliation catch the seeded pricing error every time? How much time does each stage take on this fixture?

| Stage | Median | Samples |
| --- | ---: | ---: |
| Profile ten files from memory | 139.76 ms | 5 |
| Read and validate 880 pricing rows | 43.61 ms | 5 |
| Create DuckDB stage, insert rows and execute SQL | 580.68 ms | 10 |
| Compare 880 orders against the ledger | 2.57 ms | 10 |

[Raw observations](benchmark.json) · [Benchmark code](../benchmark.py) · Linux x86-64, Python 3.12.16, DuckDB 2.0.1

Each of five passes scans the sources once and runs both the faulty and corrected transformations. The measured stages exclude fixture generation, HTTP transport, rendering, workbook export and cloud latency. The 2.57 ms comparison figure applies only to reconciliation. Creating the local stage and executing SQL account for most of the measured time.

## What the fixture demonstrates

| Question | Observed result |
| --- | --- |
| Which formula cells compiled? | 1,760 of 1,762. The two deliberate review cases were FORECAST and an unresolved workbook link. |
| Which orders differed? | All 150 qualifying orders lost ₹1,000 each in the faulty run. The other 730 were unaffected. |
| What happened after correction? | All 880 orders matched the independent reference and all 12 checks passed. |

The pricing workbook repeats two formula patterns. Cell coverage on this fixture tells us how consistently those patterns translated. It cannot predict compatibility with arbitrary Excel functions or performance on larger workloads.

## Reproduce locally

From the repository root after [setup](../README.md#quick-start), activate the virtual environment, then run each command.

```bash
python -m pytest -q
npm --prefix ui run build
python benchmark.py
```

The benchmark generates fresh files in a temporary directory, verifies both outcomes on every pass and prints JSON. Timings vary by machine.

| Test suite | Cases covered |
| --- | --- |
| [Catalogue](../tests/test_catalog.py) | Classification, bounds, hidden sheets, missing inputs, cycles and macro file rejection |
| [Pricing](../tests/test_pricing.py) | 99 and 100 cases, half-paise rounding, unsupported expressions, invalid inputs and offsetting differences |
| [Workflow](../tests/test_workflow.py) | Custom uploads, version checks, role separation, rollback, changed outputs and the Excel report |

The local suite passed 61 tests. A separate PostgreSQL smoke test retained two runs across application sessions. [Standalone GoogleSQL assertions](../sql/pricing_checks.sql) are included for a configured BigQuery environment. No live BigQuery latency or correctness result is claimed.
