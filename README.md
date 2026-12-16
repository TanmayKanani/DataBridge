# DataBridge

**Can Finance retire a pricing spreadsheet without changing what distributors pay?**

DataBridge inventories Excel and CSV sources, translates supported pricing formulas into BigQuery SQL and checks every order against an independent ledger. A reviewer can trace a revenue difference back to a workbook row before deciding whether to release the result.

The bundled FMCG scenario deliberately applies a volume discount twice. Both datasets contain 880 orders. Counting rows alone would miss **₹1,50,000 in lost revenue**.

![DataBridge showing the double discount, row exceptions and SQL responsible](docs/reconciliation.png)

## Reproduce the migration

Use Python 3.12 and Node.js 22 with npm. No cloud account is needed for the local demo.

```powershell
git clone https://github.com/TanmayKanani/DataBridge.git
cd DataBridge
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
npm --prefix ui ci
npm --prefix ui run build
.\.venv\Scripts\python -m uvicorn bridge.api:app --host 127.0.0.1 --port 8000
```

On macOS or Linux, use `python3.12 -m venv .venv` and substitute `.venv/bin/python` for the Windows interpreter path.

Open [the dashboard](http://127.0.0.1:8000) or [the API explorer](http://127.0.0.1:8000/docs). First startup creates ten synthetic sources, a reference CSV and a failed run under `state/`. To start a separate demo, set `BRIDGE_HOME` to a fresh directory before starting the server.

### Five-minute walkthrough

1. **Reconciliation** opens on the failed run. Order SO-0001 has 100 cases at ₹100 each. The reference charges ₹9,000. The faulty query deducts ₹2,000 and charges ₹8,000. The same ₹1,000 error appears on 150 orders.
2. **Catalogue** shows ownership, refresh, retention, downstream consumers, readiness and suggested classifications. Inspect Review_Queue.xlsx for a missing category, unsupported FORECAST and unresolved workbook link.
3. **Lineage** shows Product Master and Discount Rules feeding Distributor Pricing, followed by Monthly Sales and Revenue Report. Select **Column logic** to see each expression, inputs and constants.
4. Return to **Reconciliation** and choose **Remove extra discount & rerun**. The new run reuses the saved ledger. The original failed run remains available in the selector.
5. In **Releases**, enter a demo reviewer name and approve. Enter a different publisher name and publish. Download the active CSV. To demonstrate rollback, validate and release a second run, then roll it back.
6. Check **Audit trail** and download **Export Excel**. The report contains inventory, column profiles, classifications, readiness, recommendations, formula logic, checks, exceptions and audit events.

| Measure | Reference | Fault injected | Corrected |
|---|---:|---:|---:|
| Orders | 880 | 880 | 880 |
| Cases | 51,500 | 51,500 | 51,500 |
| Discount | ₹1,50,000 | ₹3,00,000 | ₹1,50,000 |
| Net revenue | ₹50,00,000 | ₹48,50,000 | ₹50,00,000 |
| Orders with differences | — | 150 | 0 |
| Checks passed | — | 8/12 | 12/12 |

The [fixture generator](bridge/demo.py) calculates the independent ledger using agreed per-case prices of ₹90 for 150 bulk orders and ₹100 for 730 smaller orders. It does not read Excel result caches. All records are synthetic. This is an independent portfolio project.

## How it works

```mermaid
flowchart TD
  A[Excel and CSV] --> B[Profile and classify]
  B --> C{Metadata and dependencies ready?}
  C -->|No| D[Steward review]
  C -->|Yes| E[Parse pricing formulas]
  E --> F[DuckDB or BigQuery]
  F --> G{Reconcile by order ID}
  H[Independent reference CSV] --> G
  G -->|Mismatch| D
  G -->|Pass| I[Owner approval]
  I --> J[Publisher releases version]
  J --> K[Active CSV]
  J --> L[Rollback to previous release]
```

![Source catalogue with six business classifications, owners and readiness](docs/catalogue.png)

| Component | Implementation |
|---|---|
| [Intake and catalogue](bridge/catalog.py) | openpyxl and CSV profiling, SHA-256 snapshots, six explainable name and header rules, manual overrides, graph traversal and cycle detection |
| [Compiler](bridge/formula.py) | Excel tokens → expression tree → validated numeric expressions and CASE WHEN |
| [Pricing engine](bridge/pricing.py) | SQLGlot parses GoogleSQL. DuckDB runs the local decimal equivalent. The optional BigQuery client creates versioned staging and candidate tables. |
| [Governance](bridge/api.py) | FastAPI checks source revisions, candidate hashes, decisions and active versions. [SQLite or PostgreSQL](bridge/store.py) persists one workspace document. |
| [Reviewer interface](ui/app.tsx) | React, TypeScript and Tailwind with a searchable column dictionary, order exceptions and [XlsxWriter export](bridge/report.py) |

### Bring your own data

Use **Catalogue → Import Excel / CSV** to profile a batch. The first non-empty row supplies headers. Empty rows and trailing formatted cells are ignored within the sheet size limit. The scanner records physical row numbers, hidden sheets, named ranges, distinct counts, blanks, duplicate rows and examples. Uploading identical bytes under the same current filename is idempotent. A changed file starts a new version requiring metadata review.

The six categories are master, reference, mapping, operational parameters, external-provider and transactional data. An unmatched source needs classification. Readiness assigns 25 points to formula compatibility, 20 to quality, 20 to dependencies, 15 to schema, 10 to metadata and 10 to ownership. A high score cannot override a blocking issue.

For executable migrations, use an XLSX first sheet with these columns in order. Complete the metadata and select **Formula logic → Validate** with a UTF-8 reference CSV.

| order_id | sku | quantity | price | discount | revenue |
|---|---|---:|---:|---|---|
| X001 | P01 | 100 | 100 | `=ROUND(IF(C2>=100,C2*D2*0.10,0),2)` | `=ROUND(C2*D2-E2,2)` |

```csv
order_id,quantity,discount,revenue
X001,100,1000.00,9000.00
```

Use unique text order IDs, whole nonnegative quantities and nonnegative prices with up to two fractional digits. Fill both formulas down consistently. Supported operations include same-row numeric references, parentheses, addition, subtraction, multiplication, comparisons in IF and ROUND to two places. Halfway amounts round away from zero. Blank and invalid pricing inputs stop validation. Exact decimal comparisons allow zero variance. The twelve checks cover row and unique key counts, duplicate and blank keys, missing and extra keys, and totals and per-order differences for three metrics.

## Tests and measurements

From the activated Python environment, run `python -m pytest -q` and `python benchmark.py`. A clean installation passed **60 tests** including 99/100 thresholds, rounding, offsetting errors, incomplete dependencies, stale approvals, altered candidates and rollback.

| Local stage | Median | Observations |
|---|---:|---:|
| Profile 10 files from memory | 139.76 ms | 5 |
| Read and validate 880 source rows | 43.61 ms | 5 |
| Create DuckDB stage, insert and execute SQL | 580.68 ms | 10 |
| Compare 880 orders | 2.57 ms | 10 |

[Raw samples](docs/benchmark.json) · [Benchmark code](benchmark.py) · Linux x86-64, Python 3.12.16, DuckDB 2.0.1. Each of five passes executes both scenarios. Fixture creation, HTTP, rendering and cloud latency are excluded. **1,760 of 1,762 formula cells** compiled across the samples. The two exceptions were seeded review cases. **880 of 880 orders** agreed after correction. Repeated formulas use two pricing patterns, so this measures coverage of this fixture only.

## Optional services and limits

- Install `python -m pip install -r requirements-cloud.txt` for the optional clients. Set `DATABASE_URL` to a PostgreSQL connection URI for a dedicated empty database. Keep its matching state directory across restarts. A local PostgreSQL smoke test verified persistence across two application sessions.
- To run on BigQuery, configure Application Default Credentials and set `BQ_DATASET` to an existing `project.dataset` with job and table creation access. Restart, then enable **Use BigQuery** on Formula logic. This uploads pricing inputs and can incur charges. Manage expiry on the dataset. [Standalone GoogleSQL boundary checks](sql/pricing_checks.sql) are included. Live cloud execution has not been verified. Publication switches the application’s active CSV pointer. BigQuery candidates remain separate tables.
- Run locally with trusted data. Identities are self-reported. Configure distinct `REVIEW_KEY` and `PUBLISH_KEY` values together to gate decisions. The demo lacks production authentication, tenant isolation and tamper-proof audit storage. Keep credentials outside the repository.
- Workbook-level links are declared by the demo or a steward. Column dependencies come from parsed formulas. External workbooks, macros, cross-row calculations, aggregate ranges and lookups require review. Only the pricing contract runs end to end. Other files support profiling and governance.
- Intake limits are 8 MB per file, 32 MB expanded XLSX and one million cells per worksheet bounding box. Synchronous full refreshes and a single transactional workspace suit small review batches. Incremental loading, scheduled jobs and large-scale cloud benchmarks remain future work.
