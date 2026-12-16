from io import BytesIO

import pytest
from openpyxl import Workbook

from bridge.catalog import assess, scan


@pytest.mark.parametrize(
    "name,category",
    [
        ("Product_Master", "Master data"),
        ("Currency_Codes", "Reference data"),
        ("SKU_Mapping", "Mapping data"),
        ("Discount_Rules", "Operational parameters"),
        ("Market_Research", "External-provider data"),
        ("Sales", "Transactional data"),
        ("Unknown", "Unclassified"),
    ],
)
def test_rules(name, category):
    assert scan(name + ".csv", b"id\n1")["category"] == category


def test_bounds_and_hidden_sheet():
    b = Workbook()
    s = b.active
    s.append([])
    s.append(["sku", "quantity"])
    s.append(["A", 1])
    s.append([])
    s.append(["A", 1])
    s["Z90"].number_format = "0.00"
    b.create_sheet("Settings").sheet_state = "hidden"
    buf = BytesIO()
    b.save(buf)
    sheet, hidden = scan("orders.xlsx", buf.getvalue())["sheets"]
    assert (
        sheet["header"],
        sheet["rows"],
        sheet["duplicates"],
        len(sheet["columns"]),
    ) == (2, 2, 1, 2)
    assert hidden["hidden"]


def test_cycles_and_missing_links():
    files = {k: scan(k + ".csv", b"quantity\n1") for k in "abcdef"}
    for k, up in zip(files, ["b", "a", "b", "z", "", "e"]):
        files[k]["links"] = list(up)
        files[k]["meta"] = dict.fromkeys(files[k]["meta"], "ok")
    result = assess(files)
    assert result == {"order": ["e", "f"], "cycles": [["a", "b"]]}
    assert "Review upstream: z" in files["d"]["issues"]


def test_formula_cycle():
    assert "Circular formula" in scan("x.csv", b"a,b\n=B2,=A2")["sheets"][0]["issues"]


def test_reject_macros():
    with pytest.raises(ValueError):
        scan("x.xlsm", b"abc")
