![DataBridge — Excel migration and SQL reconciliation](docs/assets/databridge.svg)

<p align="center">
  <a href="#quick-start"><b>Run locally</b></a> &nbsp; · &nbsp;
  <a href="examples/README.md"><b>Inspect the Excel files</b></a> &nbsp; · &nbsp;
  <a href="docs/architecture.md">Architecture</a> &nbsp; · &nbsp;
  <a href="docs/benchmarks.md">Benchmarks</a> &nbsp; · &nbsp;
  <a href="docs/guide.md">User guide</a>
</p>

**All 880 orders arrived. ₹1,50,000 of revenue went missing.** In this synthetic distributor pricing case, a SQL transformation applies the volume discount twice. A row-count check passes. DataBridge finds all 150 affected orders and blocks publication.

DataBridge helps data owners decide when a spreadsheet can be retired. It records who owns each file, traces pricing formulas into SQL and compares the result with an independent ledger before release.

[![Failed run showing the order differences and the SQL that doubled the discount](docs/reconciliation.png)](docs/reconciliation.png)

## What changed after the fix?

| Control | Faulty SQL | Corrected SQL |
| :--- | ---: | ---: |
| Orders | 880 | 880 |
| Total discount | ₹3,00,000 | ₹1,50,000 |
| Net revenue | ₹48,50,000 | ₹50,00,000 |
| Orders with differences | 150 | **0** |
| Checks passed | 8 of 12 | **12 of 12** |
| Release decision | Blocked | Awaiting review |

Order `SO-0001` shows the error in one line. At ₹100 per case, 100 cases cost ₹10,000. The agreed discount is ₹1,000. The faulty query deducts ₹2,000. Removing the extra multiplier restores ₹1,000 on each of 150 qualifying orders.

**Explore without installing** &nbsp; [Excel review report](examples/DataBridge-review.xlsx) · [Source workbook](examples/Distributor_Pricing.xlsx) · [Reference CSV](examples/expected.csv) · [Corrected dashboard](docs/assets/corrected.png)

## Master data workflow

| Step | What a reviewer can do |
| --- | --- |
| [Inventory](docs/guide.md#catalogue) | Profile Excel and CSV files, review six classification rules and record owners, refresh schedules, consumers and retention. |
| [Trace](docs/architecture.md#dependencies-and-readiness) | Follow dependencies from product master and discount rules to monthly sales. Inspect the readiness score and blocking issues. |
| [Reconcile](docs/guide.md#pricing-contract) | Compare Excel expressions with generated SQL, then locate differences by order ID and worksheet row. |
| [Release](docs/guide.md#approval-and-rollback) | Approve a verified run, publish as a second reviewer, export the audit evidence or restore an earlier release. |

<details>
<summary><b>View the catalogue and the corrected run</b></summary>

### Catalogue

![Workbook owners, business categories, readiness and review status](docs/catalogue.png)

### Corrected run

![All twelve checks pass and the SQL revenue matches the independent ledger](docs/assets/corrected.png)

</details>

## Quick start

Use **Python 3.12**, **Node.js 22** and npm. Clone the repository, then run the setup commands from its root.

```bash
git clone https://github.com/TanmayKanani/DataBridge.git
cd DataBridge
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
npm --prefix ui ci
npm --prefix ui run build
.\.venv\Scripts\python -m uvicorn bridge.api:app --host 127.0.0.1 --port 8000
```

<details>
<summary><b>macOS and Linux</b></summary>

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm --prefix ui ci
npm --prefix ui run build
.venv/bin/python -m uvicorn bridge.api:app --host 127.0.0.1 --port 8000
```

</details>

Open [DataBridge](http://127.0.0.1:8000), select **Remove extra discount & rerun**, then open **Releases**. The original failed run remains available for comparison. The [walkthrough](docs/guide.md) covers uploads, sign-off and rollback.

## Engineering notes

- **Stack** &nbsp; FastAPI, openpyxl, DuckDB, React, TypeScript and Tailwind. SQLite stores local metadata. PostgreSQL is optional.
- **Evidence** &nbsp; [61 tests](tests/) cover pricing boundaries, precision, dependency cycles, approval checks and exports. The [local benchmark](docs/benchmarks.md) measured 2.57 ms median reconciliation time for 880 orders, excluding SQL execution.
- **Scope** &nbsp; The catalogue accepts general XLSX and CSV files. Executable migration supports the documented pricing layout. The BigQuery adapter is available for configured projects. Live cloud execution remains unverified.

[Backend](bridge/) · [Frontend](ui/) · [GoogleSQL checks](sql/pricing_checks.sql) · [Local API explorer](http://127.0.0.1:8000/docs)
