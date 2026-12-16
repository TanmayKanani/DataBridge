from decimal import Decimal as D

import pytest

from bridge.formula import compile_cell
from bridge.pricing import SCHEMA, execute, number, reconcile, reference


def compile_rule(text):
    return compile_cell(text, 2, SCHEMA, SCHEMA[2:])[0]


@pytest.mark.parametrize(
    "q,p,discount,net",
    [
        (0, "32.35", "0", "0"),
        (99, "100", "0", "9900"),
        (100, "100", "1000", "9000"),
        (101, "0.05", "0.51", "4.54"),
        (125, "9.99", "124.88", "1123.87"),
    ],
)
def test_sql_boundary_and_half_up(q, p, discount, net):
    rules = {
        "discount": {"sql": compile_rule("=ROUND(IF(C2>=100,C2*D2*0.10,0),2)")},
        "revenue": {"sql": compile_rule("=ROUND(C2*D2-E2,2)")},
    }
    actual, sql, _ = execute([("a", "b", q, D(p), 2)], rules)
    assert actual == [("a", q, D(discount), D(net), 2)]
    assert "NUMERIC '0.10'" in sql


@pytest.mark.parametrize(
    "x", [None, "", " ", True, "oops", "-1", "NaN", "1.005", "1e3", "10000000000"]
)
def test_invalid_amount(x):
    with pytest.raises(ValueError):
        number(x)


def test_fractional_quantity():
    with pytest.raises(ValueError):
        number("1.5", 0)


@pytest.mark.parametrize(
    "formula",
    [
        "=SUM(C2:C3)",
        "=B2",
        "=C1",
        "=C$2",
        "=D2/0",
        "=ROUND(C2,1)",
        "=IF(C2,1,0)",
        "=C2^2",
        "=Z2",
        "=C2>D2",
        "=C2+(C2>D2)",
    ],
)
def test_unsupported(formula):
    with pytest.raises(ValueError):
        compile_rule(formula)


@pytest.mark.parametrize("op", [">=", "<=", "<>", "=", "<", ">"])
def test_conditions(op):
    assert "CASE WHEN" in compile_rule(f"=IF($C2{op}10,1,0)")


def test_precedence():
    assert compile_rule("=C2+D2*E2") == "(`quantity` + (`price` * `discount`))"


def test_bad_reference():
    with pytest.raises(ValueError):
        reference(b"id,amount\nA,3")


BASE = [("a", 1, D(2), D(10)), ("b", 2, D(3), D(20))]


@pytest.mark.parametrize(
    "rows",
    [
        [],
        BASE[:1],
        BASE + [BASE[0]],
        BASE + [("c", 1, 0, 0)],
        [("", 1, 2, 10), BASE[1]],
        [("a", 1, 2, 11), ("b", 2, 3, 19)],
        [("a", 1, 2, D("10.01")), BASE[1]],
    ],
)
def test_reconciliation_blocks_invalid_results(rows):
    assert not reconcile(BASE, [(*r, i) for i, r in enumerate(rows)])["passed"]


def test_order_independent():
    assert reconcile(BASE, [(*r, i) for i, r in enumerate(reversed(BASE))])["passed"]
