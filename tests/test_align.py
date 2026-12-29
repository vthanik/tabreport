"""Numbers line up as in R."""

import json
from pathlib import Path

import pandas as pd
import pytest
import same

import tabular_report as tr
from tabular_report._align import NBSP, align
from tabular_report._errors import InputError
from tabular_report._measure import em
from tabular_report._resolve import resolve

CASES = json.loads(
    (Path(__file__).parent / "reference/decimals.json").read_text("utf-8")
)


@pytest.mark.parametrize(
    "case", CASES, ids=lambda c: f"{c['font']}-{c['grouped']}-{c['cells'][0]!r}"
)
def test_decimals_as_in_r(case, layout_as_in_r):
    data = pd.DataFrame({"g": list("aabb"), "l": list("abcd"), "x": case["cells"]})
    report = tr.Report(data, columns=["l", "x"]).style(columns="x", align="decimal")
    report = report.page(font=case["font"])
    if case["grouped"]:
        report = report.groups("g")
    table = resolve(report._data, report._says)[0]
    got = [row.cells[-1].plain for row in table.body if row.kind == "body"]
    # One difference is meant, and `brackets()` says why.
    assert got == [same.brackets(text) for text in case["aligned"]]


def cells(report, column=1):
    body = resolve(report._data, report._says)[0].body
    texts = [r.cells[column].plain for r in body if r.kind == "body"]
    return [text.replace("\u00a0", "_") for text in texts]


def test_no_gap_stands_before_a_closing_bracket():
    data = pd.DataFrame(
        {
            "l": list("abcd"),
            "n": ["123 (100)", "12 (3.4)", "1 (10.25)", "0"],
            "p": ["12 (100%)", "3 (62.5%)", "1 [2]", "4 [2.25]"],
            "e": ["12 (100) [7]", "3 (62.5) [12.5]", "1 (2) [3]", "4"],
            "ci": ["1.5 (1, 2)", "2.25 (0.5, 12.75)", "3 (1.1, 2.2)", "7"],
        }
    )
    names = ["n", "p", "ci", "e"]
    report = tr.Report(data, columns=["l", *names]).style(
        columns=names, align="decimal"
    )
    assert cells(report, 1) == [
        "123 (100)___",
        "_12 (__3.4)_",
        "__1 (_10.25)",
        "__0_________",
    ]
    assert cells(report, 2) == [
        "12 (100%)__",
        "_3 (_62.5%)",
        "_1 [2]_____",
        "_4 [2.25]__",
    ]
    assert cells(report, 4) == [
        "12 (100)__ [_7]__",
        "_3 (_62.5) [12.5]",
        "_1 (__2)__ [_3]__",
        "_4_______________",
    ]
    third = cells(report, 3)
    assert third[1] == "2.25 (0.5, 12.75)" and third[2] == "3___ (1.1, _2.2)_"
    for text in (*cells(report, 1), *cells(report, 2), *third):
        assert "_)" not in text and "_%" not in text and "_]" not in text


def statistics():
    return pd.DataFrame(
        {
            "label": ["n (missing)", "Mean (SD)", "Median", "Min - Max"] * 2,
            "line": ["n", "mean", "median", "range"] * 2,
            "x": [
                *("86 (0)", "75.2 (8.59)", "76.0", "52 - 89"),
                *("9 (1)", "162.8 (12.77)", "60.6", "134.0 - 186.2"),
            ],
        }
    )


def test_rows_of_the_same_kind_line_up_together():
    report = tr.Report(statistics(), columns=["label", "x"])
    report = report.style(columns="x", align="decimal")
    # Without it, the longest cells of the whole column decide.
    assert cells(report)[0] == "_86__ (_0)___"
    by_line = report.style(columns="x", align_by="line")
    assert cells(by_line) == [
        *("_86 (0)______", "_75.2 (_8.59)", "_76.0________", "_52__ - _89__"),
        *("__9 (1)______", "162.8 (12.77)", "_60.6________", "134.0 - 186.2"),
    ]
    with pytest.raises(tr.TabularReportError, match="'lines'"):
        report.style(columns="x", align_by="lines")


def test_rows_of_the_same_kind_line_up_in_all_groups():
    data = statistics().assign(g=list("aaaabbbb"))
    report = tr.Report(data, columns=["label", "x"]).groups("g")
    report = report.style(columns="x", align="decimal", align_by="line")
    assert cells(report)[1] == "_75.2 (_8.59)"
    assert cells(report)[5] == "162.8 (12.77)"


def test_the_order_of_the_rows_does_not_matter():
    data = statistics().assign(s=list("aabbaabb"))
    report = tr.Report(data, columns=["label", "x"]).split_by("s")
    report = report.style(columns="x", align="decimal", align_by="line")
    assert [len(t.body) for t in resolve(report._data, report._says)] == [4, 4]
    assert cells(report) == [
        "_86 (0)______",
        "_75.2 (_8.59)",
        "__9 (1)______",
        "162.8 (12.77)",
    ]


def test_a_missing_key_is_a_kind_of_its_own():
    data = statistics()
    data.loc[[0, 4], "line"] = None
    report = tr.Report(data, columns=["label", "x"])
    report = report.style(columns="x", align="decimal", align_by="line")
    assert cells(report)[0] == "_86 (0)______"


@pytest.mark.parametrize(
    "texts",
    [
        ["Week 8", "Week 12", "Baseline"],
        ["Week 8 (n=4)", "Week 12 (n=10)"],
        ["Q1", "Q3 2024"],
    ],
)
def test_the_number_in_a_name_gets_no_gap(texts):
    out = align(texts, [0] * len(texts), len)
    assert [t.rstrip(NBSP) for t in out] == texts


def test_a_number_after_a_sign_still_lines_up():
    assert align(["p = 0.02", "$5.0", "NE"], [0, 0, 0], len)[1].startswith("$")
    assert align(["n = 5", "n = 12"], [0, 0], len)[0] == f"n = {NBSP}5"


def test_a_row_with_its_own_side_gets_no_spaces():
    data = pd.DataFrame({"l": list("abcd"), "x": ["N = 41", "9 (22.0)", "12", "x"]})
    report = tr.Report(data).style(columns="x", align="decimal")
    centred = report.style(columns="x", rows={"l": "a"}, align="center")
    left = report.style(columns="x", rows={"l": "a"}, align="left")
    numbers = ["_9 (22.0)", "12_______"]
    assert cells(centred)[:3] == ["N = 41", *numbers]
    assert cells(left)[:3] == ["N = 41", *numbers]
    assert body_side(centred) == "center" and body_side(left) == "left"
    # A later step for the whole column wins.
    again = centred.style(columns="x", align="decimal")
    assert cells(again) == cells(report) != cells(centred)


def body_side(report):
    return resolve(report._data, report._says)[0].body[0].cells[1].look.align


def in_groups(texts, **more):
    data = pd.DataFrame({"g": list("aaabbb"), "l": list("abcdef"), "x": texts})
    report = tr.Report(data, columns=["l", "x"]).groups("g")
    return cells(report.style(columns="x", align="decimal", **more))


def test_the_brackets_of_all_groups_stand_in_one_place():
    assert in_groups(
        ["20 (23.3)", "8 (9.3)", "0", "8 (9.3)", "2 (2.3)", "3 (3.5)"]
    ) == ["20 (23.3)", "_8 (_9.3)", "_0_______", "_8 (_9.3)", "_2 (_2.3)", "_3 (_3.5)"]


def test_a_group_with_only_full_counts_stands_in_the_same_place():
    out = in_groups(["86 (100%)", "9 (100%)", "", "8 (9.3%)", "12 (14%)", "0"])
    assert [t.index("(") for t in out if "(" in t] == [3] * 4
    assert out[0] == "86 (100%)__" and out[3] == "_8 (__9.3%)"


def test_a_group_with_other_decimals_does_not_push_the_brackets_away():
    alt = ["17.6 (9.22)", "-1.0 (5.33)", "7.9 (15.61)"]
    potassium = ["4.25 (0.425)", "-0.04 (0.447)", "0.01 (0.464)"]
    assert in_groups([*alt, *potassium]) == [
        *("17.6 (_9.22)_", "-1.0 (_5.33)_", "_7.9 (15.61)_"),
        *("_4.25 (0.425)", "-0.04 (0.447)", "_0.01 (0.464)"),
    ]


def test_other_kinds_of_rows_stay_apart_in_all_groups():
    data = pd.DataFrame(
        {
            "g": list("aabb"),
            "l": list("abcd"),
            "kind": ["n", "count"] * 2,
            "x": ["86 (0)", "8 (12.5)", "72 (1)", "2 (2.5)"],
        }
    )
    report = tr.Report(data, columns=["l", "x"]).groups("g")
    out = cells(report.style(columns="x", align="decimal", align_by="kind"))
    assert [text.strip("_") for text in out] == [
        *("86 (0)", "8 (12.5)", "72 (1)", "2 (_2.5)")
    ]


MIXED = pd.DataFrame(
    {"label": ["Age", "Women", "Stage"], "a": ["75.2 (8.59)", "53 (61.6)", "3"]}
)


def column_a(report):
    (table,) = resolve(report._data, report._says)
    texts = ["".join(run.text for run in row.cells[1].text) for row in table.body]
    return texts, {row.cells[1].look.align for row in table.body}


@pytest.mark.parametrize(
    ("steps", "lined_up"),
    [
        (lambda r: r, True),
        (lambda r: r.page(font="Arial"), False),
        (lambda r: r.page(font="Times New Roman"), False),
        (lambda r: r.pipe(tr.journal), False),
        (lambda r: r.pipe(tr.journal).page(font="Courier New"), False),
        (lambda r: r.style(columns="a", font="Arial"), False),
        (lambda r: r.page(font="Arial").style(columns="a", font="Courier New"), True),
        (lambda r: r.page(font="Arial").style(columns="a", align="decimal"), True),
    ],
)
@pytest.mark.parametrize("said", [True, False])
def test_mixed_values_are_centered_except_in_a_typewriter_font(steps, lined_up, said):
    report = tr.Report(MIXED, columns={"label": "", "a": "Drug"})
    # Counts below the label mean numbers too, without a word from the user.
    report = (
        report.style(columns="a", align="auto") if said else report.show_n({"a": 9})
    )
    texts, sides = column_a(steps(report))
    assert sides == {"center"}
    assert (texts != list(MIXED["a"])) is lined_up


def test_a_column_of_plain_numbers_keeps_its_decimal_points_in_line():
    numbers = pd.DataFrame({"label": ["x", "y"], "a": [1.25, 10.5]})
    report = tr.Report(numbers, columns={"label": "", "a": "A"}).page(font="Arial")
    texts, _ = column_a(report)
    assert texts != ["1.25", "10.5"]


def test_centered_values_lose_the_spaces_that_lined_them_up():
    """`tabular-summary` puts such spaces in front of stars and letters."""
    padded = pd.DataFrame({"label": ["x"], "a": ["1.2 (\u2007\u20043.1)*"]})
    report = tr.Report(padded, columns={"label": "", "a": "A"})
    report = report.style(columns="a", align="auto").page(font="Arial")
    assert column_a(report)[0][0].strip(NBSP) == "1.2 (3.1)*"


def test_auto_is_only_for_the_cells_of_the_table():
    report = tr.Report(MIXED, columns={"label": "", "a": "Drug"})
    with pytest.raises(InputError, match="align='auto' is not for a title"):
        report.style(part="title", align="auto")


def test_stars_hang_behind_centered_values():
    """Centered with its stars, a value would stand left of the one above it."""
    starred = pd.DataFrame({"label": [*"xyz"], "a": ["2.1", "2.1*", "2.1***"]})
    report = tr.Report(starred, columns={"label": "", "a": "A"})
    report = report.style(columns="a", align="auto").page(font="Arial")
    none, one, three = column_a(report)[0]
    assert (none, one.strip(NBSP), three.strip(NBSP)) == tuple(starred["a"])
    room = [em(x[: x.index("2")], "Arial") for x in (one, three)]
    stars = [em("*", "Arial"), em("***", "Arial")]
    assert room == pytest.approx(stars, abs=em(NBSP, "Arial") / 2)
    assert "2.1***" in report.frame["A"].to_list()
