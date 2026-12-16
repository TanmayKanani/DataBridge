"""Small, deliberately strict Excel expression compiler."""

import re
from dataclasses import dataclass

from openpyxl.formula import Tokenizer
from openpyxl.utils import column_index_from_string

PRECEDENCE = {"=": 1, "<>": 1, ">": 1, "<": 1, ">=": 1, "<=": 1, "+": 2, "-": 2, "*": 3}


@dataclass(frozen=True)
class Expr:
    op: str
    args: tuple = ()

    def validate(self, condition=False):
        if (PRECEDENCE.get(self.op) == 1) != condition:
            raise ValueError("Comparison required only in IF condition")
        for i, term in enumerate(self.args):
            term.validate(self.op == "IF" and i == 0)

    def sql(self):
        if not self.args:
            return self.op
        terms = [arg.sql() for arg in self.args]
        if self.op == "IF":
            return "CASE WHEN %s THEN %s ELSE %s END" % tuple(terms)
        if self.op == "ROUND":
            return "ROUND(%s, 2)" % terms[0]
        return f"({terms[0]} {self.op} {terms[1]})"


def compile_cell(formula, row, headers, numeric):
    tokens = iter(t for t in Tokenizer(formula).items if t.type != "WHITE-SPACE")
    current = next(tokens, None)
    deps = set()
    constants = []

    def take(expected=None):
        nonlocal current
        if not current or expected and current.value != expected:
            raise ValueError("Incomplete expression")
        t = current
        current = next(tokens, None)
        return t

    def parse(level=1):
        t = take()
        if t.value == "(":
            node = parse()
            take(")")
        elif t.type == "FUNC":
            name = t.value[:-1].upper()
            if name not in ("IF", "ROUND"):
                raise ValueError("Unsupported function " + name)
            first = parse()
            take(",")
            if name == "IF":
                if PRECEDENCE.get(first.op) != 1:
                    raise ValueError("Expected comparison")
                yes = parse()
                take(",")
                node = Expr(name, (first, yes, parse()))
            else:
                take("2")
                node = Expr(name, (first,))
            take(")")
        elif t.subtype == "NUMBER" and re.fullmatch(r"\d{1,12}(?:\.\d{1,6})?", t.value):
            constants.append(t.value)
            node = Expr("NUMERIC '" + t.value + "'")
        elif t.subtype == "RANGE":
            match = re.fullmatch(r"\$?([A-Z]+)(\d+)", t.value)
            if not match or int(match[2]) != row:
                raise ValueError("Unresolved or cross-row reference " + t.value)
            index = column_index_from_string(match[1]) - 1
            if index >= len(headers):
                raise ValueError("Missing column")
            key = headers[index]
            if key not in numeric or not re.fullmatch("[a-z_][a-z_0-9]*", key):
                raise ValueError("Expected numeric column")
            deps.add(key)
            node = Expr(chr(96) + key + chr(96))
        else:
            raise ValueError("Unsupported token " + t.value)
        while current and PRECEDENCE.get(current.value, 0) >= level:
            op = take().value
            node = Expr(op, (node, parse(PRECEDENCE[op] + 1)))
        return node

    expr = parse()
    if current:
        raise ValueError("Unsupported operator " + current.value)
    expr.validate()
    return expr.sql(), sorted(deps), constants
