[DataBridge](../README.md) / Architecture

# From workbook to approved release

The service keeps three kinds of evidence for a migration decision. A snapshot identifies the source, a run records the calculation, and a release identifies the output consumers can download.

```mermaid
flowchart TD
    A["Excel or CSV batch"] --> B["Snapshot and profile"]
    B --> C{"Catalogue ready?"}
    C -->|No| D["Steward review"]
    C -->|Yes| E["Compile pricing formulas"]
    E --> F["DuckDB or BigQuery"]
    F --> G{"Reconcile by order ID"}
    H["Independent CSV"] --> G
    G -->|Differences| D
    G -->|Pass| I{"Owner decision"}
    I -->|Reject| D
    I -->|Approve| J["Publisher verifies output"]
    J --> K["Active CSV"]
    L["Prior release"] -->|Rollback| K
```

## Dependencies and readiness

[Catalogue rules](../bridge/catalog.py) inspect filenames and headers. The first non-empty row provides the headers. Profiling skips empty rows, ignores trailing formatted cells within the bounding limit and retains physical worksheet row numbers for exception tracing. Repeated uploads of the same current bytes under the same filename are idempotent. A change creates a new version and requires metadata review.

Workbook relationships come from the [sample manifest](../bridge/demo.py) or a steward. Formula dependencies come from parsed same-row references. These are distinct sources of lineage. For example, the pricing sample embeds its discount threshold as a constant. Its catalogue link to Discount Rules documents the business dependency.

```mermaid
flowchart TD
    P["Product Master"] --> I["Inventory"]
    P --> D["Distributor Pricing"]
    R["Discount Rules"] --> D
    D --> S["Monthly Sales"]
    S --> F["Revenue Report"]
```

Strongly connected components identify cycles. Missing inputs, cycles and other blocking issues exclude the affected sources and their downstream consumers from the topological order.

| Readiness component | Points | How it is awarded |
| --- | ---: | --- |
| Formula compatibility | 25 | Proportion of formula cells translated, full credit if there are no formulas |
| Data quality | 20 | No missing values or duplicate rows |
| Dependencies | 20 | No blocked upstream source or cycle |
| Schema | 15 | No sheet-level issues |
| Metadata | 10 | Fraction of seven required fields completed |
| Ownership | 10 | Owner recorded |

The score helps prioritise review. The list of blocking issues determines eligibility independently of the score.

## Formula translation and execution

[The compiler](../bridge/formula.py) tokenizes Excel expressions, builds a tree, validates references and comparison placement, then emits SQL. For the [pricing layout](guide.md#pricing-contract), C maps to quantity and D maps to price. The compiler records constants and inputs alongside each pattern.

```excel
=ROUND(IF(C2>=100,C2*D2*0.10,0),2)
```

The equivalent GoogleSQL computes the discount before the revenue step.

```sql
ROUND(
  CASE WHEN quantity >= NUMERIC '100'
       THEN quantity * price * NUMERIC '0.10'
       ELSE NUMERIC '0'
  END, 2
) AS discount
```

[The pricing engine](../bridge/pricing.py) parses GoogleSQL with SQLGlot. Local execution adapts quoting and numeric literals for DuckDB. The optional BigQuery client writes versioned staging and candidate tables. A successful parse alone cannot establish cloud compatibility.

## Twelve reconciliation controls

- **Identity, six checks.** Compare order counts and unique key counts. Count duplicate, blank, missing and unexpected keys.
- **Totals, three checks.** Compare quantities, discounts and revenue using exact decimal values.
- **Individual orders, three checks.** Count unequal quantities, discounts and revenue by key. Opposite errors on two orders can leave totals unchanged.

The reference ledger uses independent per-case prices. The [review workbook](../bridge/report.py) retains both the reference and candidate values. Source formulas appear as inert text in the export.

## Storage and review boundaries

[FastAPI](../bridge/api.py) records the source hash, version and metadata revision for each upstream input. Approval and publication verify the saved candidate hash. Rollback checks the prior output before switching the active pointer. A second publisher must use a different name from the reviewer.

[The store](../bridge/store.py) serializes one workspace document in SQLite or PostgreSQL. Source bytes, ledgers and CSV outputs live in the matching state directory. The [React dashboard](../ui/app.tsx) reads this workspace through the API.

The app targets small, trusted review batches. Intake allows 8 MB per file, 32 MB expanded XLSX and one million cells per worksheet bounding box. Processing is synchronous and uses full refreshes. Production deployment would require individual authentication, isolated storage, tamper-resistant audit logging and a job queue.
