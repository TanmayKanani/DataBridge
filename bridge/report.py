"""Export a self-contained review workbook. Treat source expressions as text."""

from decimal import Decimal
from io import BytesIO
from math import ceil

from xlsxwriter import Workbook


def _overview(book, state, header, amount, good, bad):
    sheet = book.add_worksheet("Overview")
    sheet.set_tab_color("#008675")
    sheet.hide_gridlines(2)
    sheet.set_landscape()
    sheet.fit_to_pages(1, 0)
    sheet.freeze_panes(5, 2)
    sheet.set_column("A:A", 10)
    sheet.set_column("B:B", 33)
    sheet.set_column("C:F", 16)
    sheet.set_column("G:I", 21)
    title = book.add_format(
        {
            "bold": True,
            "font_color": "white",
            "bg_color": "#102E38",
            "font_size": 19,
            "valign": "vcenter",
            "indent": 1,
        }
    )
    hint = book.add_format(
        {
            "font_color": "#164E4A",
            "bg_color": "#E6F6F1",
            "valign": "vcenter",
            "indent": 1,
            "text_wrap": True,
        }
    )
    sheet.set_row(0, 43)
    sheet.merge_range("A1:I1", "DataBridge    /    Migration review", title)
    sheet.set_row(1, 32)
    sheet.merge_range(
        "A2:I2",
        "Amounts in INR. Variance equals SQL revenue less reference revenue. "
        "An asterisk beside a source marks the active release.",
        hint,
    )
    sheet.write_row(
        4,
        0,
        [
            "Run",
            "Source",
            "Engine",
            "Status",
            "Checks passed",
            "Exceptions",
            "Reference",
            "SQL revenue",
            "Variance",
        ],
        header,
    )
    sheet.set_row(4, 26)
    for i, run in enumerate(state["runs"], 5):
        checks = run["checks"]
        revenue = next(c for c in checks if c["metric"] == "Total revenue")
        active = state["live"].get(run["name"], [])[-1:] == [run["id"]]
        sheet.set_row(i, 24)
        sheet.write_row(
            i,
            0,
            [
                run["id"],
                run["name"] + (" *" if active else ""),
                run["engine"],
                run["status"],
                f"{sum(c['passed'] for c in checks)} / {len(checks)}",
                len(run["exceptions"]),
            ],
        )
        sheet.write(
            i,
            3,
            run["status"],
            good if run["passed"] and run["status"] != "Rejected" else bad,
        )
        for col, value in enumerate(
            [revenue["expected"], revenue["actual"], run["variance"]], 6
        ):
            sheet.write_number(i, col, Decimal(value), amount)
    first = 7 + len(state["runs"])
    sheet.merge_range(first, 0, first, 8, "Review the evidence", header)
    sheet.set_row(first, 25)
    for i, (tab, label) in enumerate(
        [
            ("Checks", "Inspect the twelve controls for each run."),
            (
                "Exceptions",
                "Find the source row and compare quantity, discount and revenue by order.",
            ),
            ("Logic", "Compare the workbook expressions and translated SQL."),
            ("Readiness", "Review workbook dependencies and blockers before sign-off."),
            ("Audit", "Verify decisions, actors and timestamps."),
        ],
        first + 1,
    ):
        sheet.set_row(i, 22)
        sheet.write_url(i, 1, f"internal:{tab}!A1", string=tab)
        sheet.merge_range(i, 2, i, 8, label, hint)


def export(state):
    stream = BytesIO()
    with Workbook(
        stream,
        {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False},
    ) as book:
        header = book.add_format(
            {
                "bold": True,
                "font_color": "white",
                "bg_color": "#124748",
                "valign": "vcenter",
            }
        )
        amount = book.add_format({"num_format": "#,##0.00;[Red](#,##0.00);0.00"})
        good = book.add_format(
            {"font_color": "#006750", "bg_color": "#DEF7EF", "bold": True}
        )
        bad = book.add_format(
            {"font_color": "#A13516", "bg_color": "#FFECE1", "bold": True}
        )
        wrap = book.add_format({"text_wrap": True, "valign": "vcenter"})
        _overview(book, state, header, amount, good, bad)

        def table(title, fields, rows):
            sheet = book.add_worksheet(title)
            sheet.set_tab_color("#D07B49" if title == "Exceptions" else "#225661")
            sheet.freeze_panes(1, 1)
            sheet.set_row(0, 26)
            sheet.write_row(0, 0, fields, header)
            widths = [max(len(field) + 5, 12) for field in fields]
            last = 0
            for i, row in enumerate(rows, 1):
                last = i
                lines = 1
                for col, value in enumerate(row):
                    length = len(str(value))
                    widths[col] = min(62, max(widths[col], length + 4))
                    if title == "Exceptions" and col >= 3 and value != "":
                        fmt = None if col in (3, 6) else amount
                        sheet.write_number(i, col, Decimal(value), fmt)
                    elif title == "Checks" and col == 5:
                        sheet.write(
                            i, col, "Pass" if value else "Fail", good if value else bad
                        )
                    elif length > 58 and isinstance(value, str):
                        sheet.write_string(i, col, value, wrap)
                        lines = max(lines, ceil(length / 49))
                    else:
                        sheet.write(i, col, value)
                if lines > 1:
                    sheet.set_row(i, min(390, 17 * lines))
            for col, width in enumerate(widths):
                sheet.set_column(col, col, width)
            sheet.autofilter(0, 0, max(1, last), len(fields) - 1)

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
            ["Run", "Source", "Metric", "Reference", "Actual", "Result"],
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
