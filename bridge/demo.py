"""Generate an independent pricing ledger alongside editable Excel fixtures."""

import csv
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.workbook.defined_name import DefinedName

LINKS = {
    "Distributor_Pricing.xlsx": ["Product_Master.xlsx", "Discount_Rules.xlsx"],
    "Monthly_Sales.xlsx": ["Distributor_Pricing.xlsx"],
    "Inventory.xlsx": ["Product_Master.xlsx"],
    "Revenue_Report.xlsx": ["Monthly_Sales.xlsx"],
}


def generate(folder: Path):
    folder.mkdir(parents=True, exist_ok=True)

    def save(name, headers, rows):
        book = Workbook()
        sheet = book.active
        sheet.title = name
        sheet.append(headers.split())
        for row in rows:
            sheet.append(row)
        for c in sheet[1]:
            c.fill = PatternFill("solid", fgColor="123B46")
            c.font = Font(color="FFFFFF", bold=True)
            sheet.column_dimensions[c.column_letter].width = 22
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        if name == "Discount_Rules":
            book.defined_names.add(
                DefinedName("Threshold", attr_text="'Discount_Rules'!$A$2")
            )
            book.create_sheet("Notes").sheet_state = "hidden"
        book.save(folder / (name + ".xlsx"))

    save(
        "Product_Master",
        "sku category price",
        [("P01", "Biscuits", 100), ("P02", "Chocolate", 100)],
    )
    save("Discount_Rules", "threshold rate", [(100, 0.1)])
    save("Inventory", "sku stock", [("P01", 30000), ("P02", 50000)])
    save("SKU_Mapping", "local_sku global_sku", [("B01", "P01"), ("C01", "P02")])
    save(
        "Review_Queue",
        "sku category forecast legacy",
        [("P03", None, "=FORECAST(A2,B2,C2)", "='[Missing.xlsx]Data'!B2")],
    )
    (folder / "Currency_Codes.csv").write_text("currency,code\nRupee,INR\nDollar,USD\n")
    (folder / "Market_Research.csv").write_text(
        "provider,region,index_value\nPanel,West,112\n"
    )
    orders = []
    with (folder / "expected.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["order_id", "quantity", "discount", "revenue"])
        for i in range(880):
            n = i + 2
            key = f"SO-{i + 1:04}"
            bulk = i < 150
            qty = 100 if bulk else 50
            orders.append(
                [
                    key,
                    "P01" if bulk else "P02",
                    qty,
                    100,
                    f"=ROUND(IF(C{n}>=100,C{n}*D{n}*0.10,0),2)",
                    f"=ROUND(C{n}*D{n}-E{n},2)",
                ]
            )
            # Independently negotiated per-case prices for each cohort.
            net = Decimal("90.00" if bulk else "100.00") * qty
            writer.writerow([key, qty, qty * 100 - net, net])
    save("Distributor_Pricing", "order_id sku quantity price discount revenue", orders)
    save(
        "Monthly_Sales",
        "month sku revenue",
        [("June", "P01", 1350000), ("June", "P02", 3650000)],
    )
    save("Revenue_Report", "month revenue", [("June", 5000000)])


if __name__ == "__main__":
    generate(Path("state/samples"))
