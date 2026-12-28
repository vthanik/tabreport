"""Numbers line up as in R."""

import json
from pathlib import Path

import pandas as pd
import pytest

import tabular_report as tr
from tabular_report._resolve import resolve

CASES = json.loads(
    (Path(__file__).parent / "reference/decimals.json").read_text("utf-8")
)


@pytest.mark.parametrize(
    "case", CASES, ids=lambda c: f"{c['font']}-{c['grouped']}-{c['cells'][0]!r}"
)
def test_decimals_as_in_r(case):
    data = pd.DataFrame({"g": list("aabb"), "l": list("abcd"), "x": case["cells"]})
    report = tr.Report(data, columns=["l", "x"]).style(columns="x", align="decimal")
    report = report.page(font=case["font"])
    if case["grouped"]:
        report = report.groups("g")
    table = resolve(report._data, report._says)[0]
    got = [row.cells[-1].plain for row in table.body if row.kind == "body"]
    assert got == case["aligned"]
