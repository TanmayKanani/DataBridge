from io import BytesIO

from xlsxwriter import Workbook


def export(state):
    stream = BytesIO()
    with Workbook(
        stream,
        {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False},
    ) as book:
        header = book.add_format(
            {"bold": True, "font_color": "white", "bg_color": "#124748"}
        )

        def table(title, fields, rows):
            sheet = book.add_worksheet(title)
            sheet.freeze_panes(1, 1)
            sheet.write_row(0, 0, fields, header)
            sheet.set_column(0, len(fields) - 1, 26)
            for i, row in enumerate(rows, 1):
                sheet.write_row(i, 0, row)
            sheet.autofilter(0, 0, max(1, sheet.dim_rowmax), len(fields) - 1)

        files = list(state["files"].values())
        table(
            "Inventory",
            [
                "Source",
                "Version",
                "SHA-256",
                "Owner",
                "System",
                "Target",
                "Refresh",
                "Consumers",
                "Approval",
                "Retention",
            ],
            (
                [
                    f["name"],
                    f["version"],
                    f["sha"],
                    *[
                        f["meta"][k]
                        for k in (
                            "owner",
                            "source",
                            "target",
                            "refresh",
                            "consumers",
                            "approval",
                            "retention",
                        )
                    ],
                ]
                for f in files
            ),
        )
        table(
            "Profiles",
            [
                "Source",
                "Sheet",
                "Rows",
                "Hidden",
                "Column",
                "Type",
                "Missing",
                "Distinct",
            ],
            (
                [
                    f["name"],
                    s["sheet"],
                    s["rows"],
                    s["hidden"],
                    c["name"],
                    c["type"],
                    c["missing"],
                    c["distinct"],
                ]
                for f in files
                for s in f["sheets"]
                for c in s["columns"]
            ),
        )
        table(
            "Classification",
            ["Source", "Suggested", "Evidence", "Current"],
            (
                [f["name"], f["suggestion"], ", ".join(f["evidence"]), f["category"]]
                for f in files
            ),
        )
        table(
            "Readiness",
            ["Source", "Score", "Issues", "Dependencies"],
            (
                [
                    f["name"],
                    sum(f["score"].values()),
                    "; ".join(f["issues"]),
                    ", ".join(f["links"]),
                ]
                for f in files
            ),
        )
        table(
            "Recommendations",
            ["Source", "Action"],
            ([f["name"], a] for f in files for a in f["advice"]),
        )
        table(
            "Logic",
            ["Source", "Sheet", "Column", "Excel", "SQL", "Review"],
            (
                [f["name"], s["sheet"], p["column"], p["excel"], p["sql"], p["reason"]]
                for f in files
                for s in f["sheets"]
                for p in s["patterns"]
            ),
        )
        table(
            "Checks",
            ["Run", "Source", "Metric", "Reference", "Actual", "Pass"],
            (
                [r["id"], r["name"], *c.values()]
                for r in state["runs"]
                for c in r["checks"]
            ),
        )
        table(
            "Exceptions",
            [
                "Run",
                "Order",
                "Row",
                "Ref qty",
                "Ref discount",
                "Ref revenue",
                "SQL qty",
                "SQL discount",
                "SQL revenue",
            ],
            (
                [
                    r["id"],
                    e["order"],
                    e["row"],
                    *(e["expected"] or [""] * 3),
                    *e["actual"],
                ]
                for r in state["runs"]
                for e in r["exceptions"]
            ),
        )
        table(
            "Audit",
            ["UTC", "Actor", "Decision", "Subject"],
            (list(a.values()) for a in state["history"]),
        )
    return stream.getvalue()
