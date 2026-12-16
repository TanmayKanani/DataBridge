"""Run the pricing contract on DuckDB or an explicitly configured BigQuery dataset."""

import csv
import io
import re
from collections import Counter
from decimal import Decimal
from uuid import uuid4

import duckdb
import sqlglot
from openpyxl import load_workbook

SCHEMA = ["order_id", "sku", "quantity", "price", "discount", "revenue"]
METRICS = ["quantity", "discount", "revenue"]


def number(value, scale=2):
    if not re.fullmatch(r"\d{1,10}(?:\.\d{1,2})?", str(value)):
        raise ValueError("Invalid or missing numeric value")
    d = Decimal(str(value))
    if d != d.quantize(Decimal(1).scaleb(-scale)):
        raise ValueError("Unexpected precision")
    return d


def inputs(raw, profile):
    s = profile["sheets"][0]
    if profile["issues"] or [c["name"] for c in s["columns"]] != SCHEMA:
        raise ValueError("Resolve catalogue issues and verify pricing schema")
    rules = {p["column"]: p for p in s["patterns"]}
    if (
        set(rules) != set(SCHEMA[-2:])
        or any(p["count"] != s["rows"] for p in rules.values())
        or "revenue" in rules["discount"]["inputs"]
    ):
        raise ValueError("Expected uniform discount and revenue formulas")
    rows = []
    ids = set()
    sheet = load_workbook(io.BytesIO(raw), read_only=True).worksheets[0]
    for line, r in enumerate(
        sheet.iter_rows(min_row=s["header"] + 1, values_only=True), s["header"] + 1
    ):
        if all(x is None for x in r):
            continue
        key, sku, q, p = r[:4]
        if str(key).lstrip().startswith(("=", "+", "-", "@")):
            raise ValueError("Unsafe order identifier")
        if not str(key or "").strip() or not str(sku or "").strip() or str(key) in ids:
            raise ValueError(f"Invalid key or SKU at row {line}")
        ids.add(str(key))
        rows.append((str(key), str(sku), int(number(q, 0)), number(p), line))
    return rows, rules


def reference(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if reader.fieldnames != ["order_id", *METRICS]:
        raise ValueError("Expected order_id,quantity,discount,revenue")
    return [
        (
            r["order_id"],
            int(number(r["quantity"], 0)),
            number(r["discount"]),
            number(r["revenue"]),
        )
        for r in reader
    ]


def statement(rules, source, inject=False):
    discount = rules["discount"]["sql"]
    if inject:
        discount = f"({discount}) * 2"
    revenue = rules["revenue"]["sql"]
    sql = f"""WITH priced AS (
  SELECT *, {discount} AS discount
  FROM {source}
)
SELECT order_id, quantity, discount, {revenue} AS revenue, source_row
FROM priced"""
    sqlglot.parse_one(sql, read="bigquery")
    return sql


def execute(rows, rules, inject=False, dataset=None):
    version = "v" + uuid4().hex
    if dataset:
        if not re.fullmatch(r"[a-z][a-z0-9-]+\.[A-Za-z_]\w*", dataset):
            raise ValueError("Use project.dataset")
        from google.api_core.retry import Retry
        from google.cloud import bigquery as bq

        client = bq.Client(project=dataset.split(".")[0])
        table = f"{dataset}.stage_{version}"
        schema = [
            bq.SchemaField(k, t, mode="REQUIRED")
            for k, t in zip(
                SCHEMA[:4] + ["source_row"],
                ["STRING", "STRING", "INTEGER", "NUMERIC", "INTEGER"],
            )
        ]
        records = [
            dict(order_id=k, sku=s, quantity=q, price=str(p), source_row=i)
            for k, s, q, p, i in rows
        ]
        client.load_table_from_json(
            records,
            table,
            job_config=bq.LoadJobConfig(schema=schema, write_disposition="WRITE_EMPTY"),
            num_retries=3,
        ).result()
        sql = statement(rules, chr(96) + table + chr(96), inject)
        output = f"{dataset}.candidate_{version}"
        job = client.query(
            sql,
            job_config=bq.QueryJobConfig(
                destination=output, write_disposition="WRITE_EMPTY"
            ),
            retry=Retry(deadline=60),
        )
        return [tuple(r) for r in job.result()], sql, output
    sql = statement(rules, "stage", inject)
    local = re.sub(
        r"NUMERIC '([0-9.]+)'",
        r"CAST('\1' AS DECIMAL(18,6))",
        sql.replace(chr(96), '"'),
    )
    with duckdb.connect() as db:
        db.execute(
            "CREATE TABLE stage(order_id VARCHAR,sku VARCHAR,quantity BIGINT,price DECIMAL(16,2),source_row INTEGER)"
        )
        db.executemany("INSERT INTO stage VALUES (?,?,?,?,?)", rows)
        return db.execute(local).fetchall(), sql, version


def reconcile(expected, actual):
    def index(rows):
        counts = Counter(r[0] for r in rows)
        return (
            {r[0]: r[1:4] for r in rows},
            sum(n - 1 for n in counts.values()),
            sum(n for k, n in counts.items() if not str(k or "").strip()),
        )

    left, ld, lb = index(expected)
    right, rd, rb = index(actual)
    lines = {r[0]: r[4] for r in actual}
    checks = []

    def check(name, a, b):
        checks.append(dict(metric=name, expected=str(a), actual=str(b), passed=a == b))

    check("Orders", len(expected), len(actual))
    check("Unique keys", len(left), len(right))
    check("Duplicate keys", 0, ld + rd)
    check("Blank keys", 0, lb + rb)
    check("Missing orders", 0, len(left.keys() - right.keys()))
    check("Unexpected orders", 0, len(right.keys() - left.keys()))
    errors = []
    for key in sorted(left.keys() | right.keys(), key=str):
        if left.get(key) != right.get(key):
            errors.append(
                dict(
                    order=key,
                    row=lines.get(key),
                    expected=list(map(str, left.get(key, []))),
                    actual=list(map(str, right.get(key, []))),
                )
            )
    for i, name in enumerate(METRICS):
        a, b = [
            sum((row[i + 1] for row in rows), Decimal(0)) for rows in (expected, actual)
        ]
        check("Total " + name, a, b)
        check(
            "Different " + name + " values",
            0,
            sum(left[k][i] != right[k][i] for k in left.keys() & right.keys()),
        )
    return dict(
        checks=checks,
        exceptions=errors,
        passed=bool(expected) and all(c["passed"] for c in checks),
        variance=str(Decimal(checks[-2]["actual"]) - Decimal(checks[-2]["expected"])),
    )
