import csv
import hashlib
import re
from collections import Counter
from io import BytesIO, StringIO
from zipfile import ZipFile

import networkx as nx
from openpyxl import load_workbook
from openpyxl.formula.tokenizer import TokenizerError

from .formula import compile_cell

RULES = {
    "Mapping data": ["mapping", "global_sku"],
    "External-provider data": ["provider", "market_research"],
    "Reference data": ["currency", "codes"],
    "Operational parameters": ["threshold", "rules"],
    "Transactional data": ["sales", "quantity", "stock", "revenue"],
    "Master data": ["master", "category"],
}
FIELDS = ["owner", "source", "target", "refresh", "consumers", "approval", "retention"]


def kind(x):
    if str(x).startswith("="):
        return "formula"
    if re.fullmatch(r"-?\d+(?:\.\d+)?", str(x)):
        return "numeric"
    return "text"


def profile(rows, title, hidden):
    populated = [
        (i, r) for i, r in enumerate(rows, 1) if any(x not in (None, "") for x in r)
    ]
    if not populated:
        return dict(
            sheet=title,
            hidden=hidden,
            columns=[],
            rows=0,
            patterns=[],
            issues=["Empty sheet"],
            duplicates=0,
            missing=0,
        )
    start, header = populated[0]
    width = max(
        j + 1 for _, r in populated for j, x in enumerate(r) if x not in (None, "")
    )

    def pad(r):
        return list(r[:width]) + [None] * max(0, width - len(r))

    keys = [re.sub(r"\W+", "_", str(x or "").strip().lower()) for x in pad(header)]
    data = [(i, pad(r)) for i, r in populated[1:]]
    issues = []
    if not all(keys) or len(set(keys)) != width:
        issues.append("Blank or duplicate headers")
    columns = []
    for j, key in enumerate(keys):
        values = [r[j] for _, r in data if r[j] not in (None, "")]
        types = Counter(map(kind, values))
        if len(types) > 1:
            issues.append("Mixed types in " + key)
        columns.append(
            dict(
                name=key,
                type="/".join(types) or "empty",
                missing=len(data) - len(values),
                distinct=len(set(values)),
                sample=list(map(str, values[:2])),
            )
        )
    numeric = {c["name"] for c in columns if c["type"] in ("numeric", "formula")}
    patterns = {}
    for i, r in data:
        for j, x in enumerate(r):
            if "#REF!" in str(x):
                issues.append("Broken reference")
            if kind(x) != "formula":
                continue
            try:
                sql, deps, constants = compile_cell(x, i, keys, numeric)
                reason = ""
            except (ValueError, TokenizerError, RecursionError) as ex:
                sql, deps, constants, reason = "", [], [], str(ex)
                issues.append(reason)
            key = (j, sql, reason)
            if key not in patterns:
                patterns[key] = dict(
                    column=keys[j],
                    excel=x,
                    sql=sql,
                    inputs=deps,
                    constants=constants,
                    reason=reason,
                    count=0,
                )
            patterns[key]["count"] += 1
    graph = nx.DiGraph()
    for p in patterns.values():
        graph.add_edges_from((k, p["column"]) for k in p["inputs"])
    if not nx.is_directed_acyclic_graph(graph):
        issues.append("Circular formula")
    return dict(
        sheet=title,
        header=start,
        hidden=hidden,
        columns=columns,
        rows=len(data),
        patterns=list(patterns.values()),
        issues=sorted(set(issues)),
        duplicates=len(data) - len({tuple(r) for _, r in data}),
        missing=sum(c["missing"] for c in columns),
    )


def scan(name, raw):
    names = {}
    if name.lower().endswith(".csv"):
        sheets = [profile(csv.reader(StringIO(raw.decode("utf-8-sig"))), name, False)]
    elif name.lower().endswith(".xlsx"):
        with ZipFile(BytesIO(raw)) as z:
            if sum(x.file_size for x in z.infolist()) > 32000000 or any(
                "vbaproject" in x.lower() for x in z.namelist()
            ):
                raise ValueError("Large or macro-enabled workbook")
        book = load_workbook(BytesIO(raw))
        names = {k: v.attr_text for k, v in book.defined_names.items()}
        sheets = []
        for s in book:
            if s.max_row * s.max_column > 1000000:
                raise ValueError("Sheet too large")
            sheets.append(profile(s.values, s.title, s.sheet_state != "visible"))
    else:
        raise ValueError("Use .xlsx or .csv")
    signal = (
        name.lower() + " " + " ".join(c["name"] for s in sheets for c in s["columns"])
    )
    category, evidence = next(
        (
            (label, [w for w in words if w in signal])
            for label, words in RULES.items()
            if any(w in signal for w in words)
        ),
        ("Unclassified", []),
    )
    return dict(
        name=name,
        sha=hashlib.sha256(raw).hexdigest(),
        sheets=sheets,
        names=names,
        category=category,
        suggestion=category,
        evidence=evidence,
        links=[],
        meta=dict.fromkeys(FIELDS, ""),
    )


def assess(files):
    g = nx.DiGraph()
    for name, f in files.items():
        g.add_node(name)
        g.add_edges_from((k, name) for k in f["links"])
    cycles = [
        sorted(c)
        for c in nx.strongly_connected_components(g)
        if len(c) > 1 or any(g.has_edge(n, n) for n in c)
    ]
    bad = set(g) - files.keys()
    for cycle in cycles:
        bad.update(cycle)
    for name, f in files.items():
        sheets = [s for s in f["sheets"] if not s["hidden"] or s["rows"]]
        issues = [v for s in sheets for v in s["issues"]]
        if not any(s["rows"] for s in sheets):
            issues.append("No data")
        if any(s["missing"] or s["duplicates"] for s in sheets):
            issues.append("Missing values or duplicate rows")
        if f["category"] == "Unclassified":
            issues.append("Confirm classification")
        if name in bad:
            issues.append("Dependency cycle")
        if issues:
            bad.add(name)
        f["issues"] = issues
    for name, f in files.items():
        upstream = sorted(nx.ancestors(g, name) & bad)
        if upstream:
            f["issues"].append("Review upstream: " + ", ".join(upstream))
        if not all(f["meta"].values()):
            f["issues"].append("Complete metadata")
        patterns = [p for s in f["sheets"] for p in s["patterns"]]
        f["score"] = dict(
            formulas=round(
                25
                * (
                    1
                    - sum(p["count"] for p in patterns if p["reason"])
                    / max(1, sum(p["count"] for p in patterns))
                )
            ),
            quality=0
            if any(s["missing"] or s["duplicates"] for s in f["sheets"])
            else 20,
            dependencies=0 if upstream or any(name in c for c in cycles) else 20,
            schema=0 if any(s["issues"] for s in f["sheets"]) else 15,
            metadata=round(10 * sum(bool(x) for x in f["meta"].values()) / len(FIELDS)),
            ownership=10 if f["meta"]["owner"] else 0,
        )
        f["consumed_by"] = sorted(g.successors(name))
        f["advice"] = []
        if f["consumed_by"]:
            f["advice"].append("Retain for " + ", ".join(f["consumed_by"]))
        if f.get("version", 1) > 1:
            f["advice"].append(
                "Automate recurring intake. Review older versions with owner before archival."
            )
        overlaps = [
            n
            for n, v in files.items()
            if n != name
            and [c["name"] for c in v["sheets"][0]["columns"]]
            == [c["name"] for c in f["sheets"][0]["columns"]]
        ]
        if overlaps:
            f["advice"].append("Compare matching schema with " + ", ".join(overlaps))
        if not f["advice"]:
            f["advice"].append("Confirm consumers with owner before retirement review.")
    blocked = bad.copy()
    for n in bad:
        blocked.update(nx.descendants(g, n))
    return dict(
        cycles=cycles, order=list(nx.topological_sort(g.subgraph(set(g) - blocked)))
    )
