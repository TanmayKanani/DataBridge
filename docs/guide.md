[DataBridge](../README.md) / User guide

# Review a spreadsheet migration

Start the [local app](../README.md#quick-start). Its first launch creates ten synthetic sources, an independent ledger and a failed run. The demo runs locally without a cloud account.

## First review

1. In **Reconciliation**, select run 1. The reference and SQL both contain 51,500 cases across 880 orders. The discount and revenue each fail a total check and a per-order check.
2. Find `SO-0001` in **Order exceptions**. Compare the formula trace with the SQL expression. The injected multiplier doubles the calculated discount before the revenue calculation.
3. Choose **Remove extra discount & rerun**. The app reuses the saved ledger, removes the injected multiplier and writes a new result. A successful validation still needs approval.
4. Select **Export Excel**. The first sheet compares runs, and its links open the supporting checks, exceptions, logic, readiness and audit records.

[Open the sample report](../examples/DataBridge-review.xlsx) · [Check two orders manually](../examples/README.md)

## Catalogue

Use **Import Excel / CSV** for single files or a batch. Search by filename, category or column. Select a file to inspect the suggested category, matching keywords, score breakdown, column samples and downstream recommendations.

![Catalogue showing the synthetic source files](catalogue.png)

| Business category | Sample | Classification evidence |
| --- | --- | --- |
| Master data | Product_Master.xlsx | Product categories and master filename |
| Reference data | Currency_Codes.csv | Currency and code labels |
| Mapping data | SKU_Mapping.xlsx | Local and global SKU identifiers |
| Operational parameters | Discount_Rules.xlsx | Threshold and rules labels |
| External-provider data | Market_Research.csv | Provider and market research labels |
| Transactional data | Monthly_Sales.xlsx | Sales and revenue labels |

The first matching rule wins. An unmatched file needs a decision. Save the category, owner, source system, target, refresh schedule, consumers, approval process, retention policy and reviewer name. Add upstream filenames with their extensions, separated by commas. **Lineage** displays the resulting migration order and blocked sources.

Try `Review_Queue.xlsx` to see why a classification alone cannot clear a file for migration. The workbook contains a missing category value, an unsupported FORECAST formula and an unresolved link to Missing.xlsx.

## Pricing contract

For a separate trial, copy [Distributor_Pricing.xlsx](../examples/Distributor_Pricing.xlsx) to a new filename, import it, complete its catalogue entry and open **Formula logic**. Attach [expected.csv](../examples/expected.csv) and choose **Validate**. Use **Simulate double discount** to exercise the same failure on this copy.

The first worksheet must use these six columns in this order. Fill the two formula columns down consistently.

| Column | Field | Example in row 2 |
| --- | --- | --- |
| A | `order_id` | SO-0001 |
| B | `sku` | P01 |
| C | `quantity` | 100 |
| D | `price` | 100 |
| E | `discount` | `=ROUND(IF(C2>=100,C2*D2*0.10,0),2)` |
| F | `revenue` | `=ROUND(C2*D2-E2,2)` |

Use unique, nonblank text IDs, a nonblank SKU, whole nonnegative quantities and nonnegative prices with at most two decimal places. Blank or invalid pricing inputs block execution. The UTF-8 reference CSV must have exactly these headers in order.

```csv
order_id,quantity,discount,revenue
SO-0001,100,1000.00,9000.00
```

The compiler accepts same-row numeric references, parentheses, addition, subtraction, multiplication, comparisons in IF and ROUND to two places. Halfway values round away from zero. A quantity of 99 earns no discount. A quantity of 100 qualifies. Macros, aggregate ranges, cross-row references, external links and lookups require manual review.

## Approval and rollback

1. In **Releases**, select a passing run and enter a reviewer name. Choose **Approve** or **Reject**.
2. For an approved run, enter a different publisher name and choose **Publish**. Download the active CSV. The current source revisions and saved output hash must still match.
3. To exercise rollback, validate and publish another run for the same source. Select the newer active run and choose **Rollback**. The previous release becomes active again. Check **Audit trail** for the sequence of decisions.

Local identities are self-reported. Use trusted data on localhost. Optional role keys restrict decisions but do not authenticate individual people.

## Configuration

Set variables in the server environment before startup. To use either optional database client, install `python -m pip install -r requirements-cloud.txt` in the virtual environment.

| Variable | Effect |
| --- | --- |
| `BRIDGE_HOME` | Directory for snapshots, ledgers, CSV outputs and the default SQLite file. Defaults to `state/`. Choose a fresh directory for a separate SQLite demo. |
| `DATABASE_URL` | PostgreSQL connection URI for a dedicated database. Retain its associated files across restarts. |
| `REVIEW_KEY` and `PUBLISH_KEY` | Configure both with distinct values. Enter the appropriate key on the Releases screen. |
| `BQ_DATASET` | Existing `project.dataset` for optional cloud runs using Application Default Credentials. |

For BigQuery, enable **Use BigQuery** on the Formula logic screen. This sends input data to the configured project and can incur charges. Use a dedicated dataset with job and table creation access and configure expiry for staging and candidate tables. The application publishes a CSV through its own active release pointer. It does not swap a production BigQuery table.

**Troubleshooting** — If the dashboard is missing, run `npm --prefix ui ci` followed by `npm --prefix ui run build` and start the server from the repository root. If a source changed after validation, inspect its dependencies and run validation again. Replacing the original pricing workbook requires an updated reference CSV.
