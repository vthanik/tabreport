"""The example tables, and zeros from SAS transport files."""

import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd
import polars as pl
import pytest
from tables import ARMS, SAFETY
from test_report import texts

import tabular_report as tr

SAS_ZERO = 5.397605346934028e-79
"""What pandas.read_sas() gives for a 0 in an XPT file."""


def percent(count, whole):
    """With one digit, and a half goes up, as SAS prints it."""
    exact = Decimal(100 * count) / Decimal(whole)
    return str(exact.quantize(Decimal("0.1"), ROUND_HALF_UP))


@pytest.mark.parametrize("make", [tr.data.demographics, tr.data.adverse_events])
def test_a_half_goes_up_in_every_percentage(make):
    data, seen = make(), 0
    for arm in ARMS:
        for text in data[arm]:
            if found := re.fullmatch(r"(\d+) \((\d+\.\d)\)", text):
                seen += 1
                assert found[2] == percent(int(found[1]), SAFETY[arm]), text
    assert seen >= 24


def test_a_half_goes_up_in_means_and_quartiles():
    demo = tr.data.demographics().set_index("stat_label")
    assert demo.loc["BLACK OR AFRICAN AMERICAN", "drug_50"] == "6 (6.3)"
    assert demo.loc["Q1, Q3", "placebo"] == "69.3, 81.8"  # 69.25 and 81.75
    sexes = tr.data.blood_pressure_by_sex()
    row = sexes.query(
        "sex == 'F' and paramcd == 'SYSBP' and visit == 'Week 16' "
        "and stat_label == 'Mean (SD)'"
    )
    assert list(row["drug_50"]) == ["136.9 (14.0)"]


def test_a_half_goes_up_in_the_examples():
    folder = Path(__file__).parents[1] / "docs/examples"
    code = "".join(path.read_text("utf-8") for path in folder.glob("*.py"))
    assert "6 (6.3)" in code and "73 (91.3)" in code
    assert "6 (6.2)" not in code and "73 (91.2)" not in code


@pytest.mark.parametrize("frame", [pd.DataFrame, pl.DataFrame])
def test_a_zero_from_a_sas_file_is_zero(frame):
    data = frame({"x": [SAS_ZERO, -SAS_ZERO, 1.5, None, 1e-60]})
    assert texts(tr.Report(data)) == [["0"], ["0"], ["1.5"], [""], ["1e-60"]]
    two = tr.Report(data).style(columns="x", format=lambda v: "nil" if v == 0 else "x")
    assert texts(two) == [["nil"], ["nil"], ["x"], [""], ["x"]]
    assert texts(two.style(columns="x", format="g"))[0] == ["0"]


@pytest.mark.parametrize(
    "zero",
    [{"rows": {"x": 0}}, {"rows": lambda d: d["x"] == 0}, {"cells": lambda d: d == 0}],
)
@pytest.mark.parametrize("frame", [pd.DataFrame, pl.DataFrame])
def test_conditions_see_the_zero_of_a_sas_file(frame, zero):
    if frame is pl.DataFrame and callable(next(iter(zero.values()))):
        zero = {next(iter(zero)): pl.col("x") == 0}
    report = tr.Report(frame({"x": [SAS_ZERO, 1.5, None]})).style(**zero, bold=True)
    assert [row.cells[0].look.bold for row in report._whole()[0].body] == [
        True,
        None,
        None,
    ]


def test_a_sas_zero_in_a_column_of_mixed_values():
    data = pd.DataFrame({"x": pd.Series([SAS_ZERO, "a"], dtype=object)})
    assert texts(tr.Report(data)) == [["0"], ["a"]]
