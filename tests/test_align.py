"""Numbers line up as in R."""

import io
import json
import re
from pathlib import Path

import pandas as pd
import pdfplumber
import pytest
import same
from seen import Told, looks, pages, table_of

import tabreport as tr
from tabreport._align import NBSP, align
from tabreport._measure import FIGURE, em, in_digits

SPACES = NBSP + FIGURE

CASES = json.loads(
    (Path(__file__).parent / "reference/decimals.json").read_text("utf-8")
)


def font(name):
    return tr.Theme().font(name)


@pytest.mark.parametrize(
    "case", CASES, ids=lambda c: f"{c['font']}-{c['grouped']}-{c['cells'][0]!r}"
)
def test_decimals_as_in_r(case, layout_as_in_r):
    data = pd.DataFrame({"g": list("aabb"), "l": list("abcd"), "x": case["cells"]})
    sections = "g" if case["grouped"] else None
    report = tr.Report(data, row_labels="l", row_groups=sections, columns=["x"])
    report = report.column_headers({"x": "x"}).cells(columns="x", align="decimal")
    report = report.theme(font(case["font"]))
    table = table_of(report)
    got = [row.cells[-1].plain for row in table.body if row.kind == "body"]
    # One difference is meant, and `brackets()` says why.
    assert got == [same.brackets(text) for text in case["aligned"]]


def cells(report, column=1):
    body = table_of(report).body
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
    report = tr.Report(data, columns=["l", "n", "p", "ci", "e"]).column_headers(
        {name: name for name in ["l", *names]}
    )
    report = report.cells(columns=names, align="decimal")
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


def told(data, kinds, **words):
    """A table of another package that knows the numbers behind its cells."""
    numbers = [{"x": dict.fromkeys(kind.split(), 1.0)} for kind in kinds]
    return Told(data, row_labels="label", numbers=numbers, **words)


KINDS = ["n missing", "mean sd", "median", "min max"] * 2


def statistics():
    return pd.DataFrame(
        {
            "label": ["n (missing)", "Mean (SD)", "Median", "Min - Max"] * 2,
            "x": [
                *("86 (0)", "75.2 (8.59)", "76.0", "52 - 89"),
                *("9 (1)", "162.8 (12.77)", "60.6", "134.0 - 186.2"),
            ],
        }
    )


def test_cells_with_the_same_statistics_line_up_together():
    # Without the numbers, the longest cells of the whole column decide.
    assert cells(tr.Report(statistics(), row_labels="label"))[0] == "_86__ (_0)___"
    assert cells(tr.Report(told(statistics(), KINDS))) == [
        *("_86 (0)______", "_75.2 (_8.59)", "_76.0________", "_52__ - _89__"),
        *("__9 (1)______", "162.8 (12.77)", "_60.6________", "134.0 - 186.2"),
    ]


def test_cells_with_the_same_statistics_line_up_in_all_sections():
    data = statistics().assign(g=list("aaaabbbb"))
    report = tr.Report(told(data, KINDS, row_groups="g"))
    assert cells(report)[1] == "_75.2 (_8.59)"
    assert cells(report)[5] == "162.8 (12.77)"


def test_the_order_of_the_rows_does_not_matter():
    data = statistics().assign(s=list("aabbaabb"))
    report = tr.Report(told(data, KINDS, pages="s"))
    assert [len(t.body) for t in pages(report)] == [4, 4]
    assert cells(report) == [
        "_86 (0)______",
        "_75.2 (_8.59)",
        "__9 (1)______",
        "162.8 (12.77)",
    ]


def test_a_row_without_numbers_is_a_kind_of_its_own():
    kinds = ["", *KINDS[1:4], "", *KINDS[5:]]
    assert cells(tr.Report(told(statistics(), kinds)))[0] == "_86 (0)______"


def test_a_number_with_another_mark_gets_no_gap() -> None:
    made = align(["1,5", "1234.25", "10"], [0, 0, 0], len)
    assert made[0].strip(NBSP) == "1,5"
    made = align(["1.5", "1234,25", "10"], [0, 0, 0], len, ",")
    assert made[0].strip(NBSP) == "1.5"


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
    report = tr.Report(data).cells(columns="x", align="decimal")
    centred = report.cells(columns="x", rows={"l": "a"}, align="center")
    left = report.cells(columns="x", rows={"l": "a"}, align="left")
    numbers = ["_9 (22.0)", "12_______"]
    assert cells(centred)[:3] == ["N = 41", *numbers]
    assert cells(left)[:3] == ["N = 41", *numbers]
    assert body_side(centred) == "center" and body_side(left) == "left"
    # A later step for the whole column wins.
    again = centred.cells(columns="x", align="decimal")
    assert cells(again) == cells(report) != cells(centred)


def body_side(report):
    return table_of(report).body[0].cells[1].look.align


def in_groups(texts):
    data = pd.DataFrame({"g": list("aaabbb"), "l": list("abcdef"), "x": texts})
    report = tr.Report(data, row_labels="l", row_groups="g")
    return cells(report.cells(columns="x", align="decimal"))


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


def test_other_kinds_of_rows_stay_apart_in_all_sections():
    texts = ["86 (0)", "8 (12.5)", "72 (1)", "2 (2.5)"]
    data = pd.DataFrame({"g": list("aabb"), "label": list("abcd"), "x": texts})
    kinds = ["n missing", "n percent"] * 2
    out = cells(tr.Report(told(data, kinds, row_groups="g")))
    assert [text.strip("_") for text in out] == [
        *("86 (0)", "8 (12.5)", "72 (1)", "2 (_2.5)")
    ]


def test_the_short_form_of_a_cell_looks_the_same_in_every_section():
    texts = ["4/12 (33.3)", "0/12", "0/3", "0/12"]
    data = pd.DataFrame({"g": list("aabb"), "label": list("abab"), "x": texts})
    for given in (data, told(data, ["n N percent"] * 4)):
        out = cells(tr.Report(given, row_labels="label", row_groups="g"))
        assert [text.strip("_") for text in out] == texts


def test_rows_line_up_only_with_rows_of_the_same_line():
    data = pd.DataFrame({"label": list("abab"), "x": LIMITS})
    given = told(data, ["min max"] * 4, lines=list("xxyy"))
    assert [text.strip("_") for text in cells(tr.Report(given))] == LIMITS


def test_lines_has_one_text_for_each_row():
    data = pd.DataFrame({"label": ["a"], "x": ["1, 2"]})
    with pytest.raises(
        tr.ReportError, match=r"lines has 2 text\(s\), and the data have 1"
    ):
        tr.Report(told(data, ["min max"], lines=["x", "y"]))


LIMITS = ["1, 2", "1, 9", "1000, 2000", "900, 1800"]
MIXED = pd.DataFrame(
    {"label": ["Age", "Women", "Stage"], "a": ["75.2 (8.59)", "53 (61.6)", "3"]}
)


def column_a(report):
    (table,) = pages(report)
    texts = ["".join(run.text for run in row.cells[1].text) for row in table.body]
    return texts, {row.cells[1].look.align for row in table.body}


@pytest.mark.parametrize(
    ("steps", "lined_up"),
    [
        (lambda r: r, True),
        (lambda r: r.theme(font("Arial")), False),
        (lambda r: r.theme(font("Times New Roman")), False),
        (lambda r: r.theme(font("Arial")).cells(columns="a", align="decimal"), True),
    ],
)
@pytest.mark.parametrize("said", [True, False])
def test_mixed_values_are_centered_except_in_a_typewriter_font(steps, lined_up, said):
    # Cells that look like numbers, or numbers of subjects below the label.
    if said:
        report = tr.Report(MIXED, row_labels="label")
    else:
        report = tr.Report(MIXED).column_headers({"label": "", "a": "A"}, n={"A": 9})
    texts, sides = column_a(steps(report))
    assert sides == {"center"}
    assert (texts != list(MIXED["a"])) is lined_up


def in_a_journal(values):
    data = pd.DataFrame({"label": [str(i) for i in range(len(values))], "a": values})
    report = tr.Report(data, row_labels="label")
    return column_a(report.column_headers({"a": "A"}, n={"A": 9}).theme("journal"))


def begins(text, sign):
    """Where a sign stands in a line of Times New Roman, in digits."""
    return in_digits(text[: text.index(sign)], "Times New Roman")


def test_a_journal_lines_up_the_brackets():
    values = ["22.9 (5.0)", "120 [107, 138]", "4 (3.3)", "1,016 (47.8)", "NE (8.1, NE)"]
    texts, sides = in_a_journal([*values, "65.0", "Not reached", "", "12"])
    assert sides == {"center"}
    at = [begins(text, sign) for text, sign in zip(texts, "([(((", strict=False)]
    assert max(at) - min(at) <= 0.5  # half a digit is the smallest space
    assert not texts[3].startswith((NBSP, FIGURE))  # the widest before its bracket
    # All are equally wide, so the numbers stand as one block below the label.
    wide = [in_digits(text, "Times New Roman") for text in (*texts[:6], texts[8])]
    assert max(wide) - min(wide) <= 1
    assert [text.strip(SPACES) for text in texts[:5]] == values
    # A value without a bracket ends where the others have their bracket.
    assert (
        abs(in_digits(texts[5].rstrip(SPACES) + " ", "Times New Roman") - at[0]) <= 0.5
    )
    assert texts[6:8] == ["Not reached", ""]


def test_a_journal_lines_up_the_points_where_no_value_has_a_bracket():
    texts, _ = in_a_journal(["<0.001", "0.13", "12.5"])
    at = [begins(text, ".") for text in texts]
    assert max(at) - min(at) <= 0.5
    texts, _ = in_a_journal(["0", "291", "40, 82"])
    assert [text.strip(SPACES) for text in texts] == ["0", "291", "40, 82"]
    assert [text.index(text.strip(SPACES)) for text in texts] == [2, 0, 1]


def own_width(values, width=None, **words):
    """The values of a journal column, as `column_a` finds them."""
    data = pd.DataFrame({"label": [str(i) for i in range(len(values))], "a": values})
    report = tr.Report(data, row_labels="label").theme("journal")
    return column_a(report.cells(columns="a", width=width, **words))[0]


def test_a_value_wider_than_its_journal_column_takes_no_room_from_the_others():
    wide = "65.0 [56.5, 70.0]"
    texts = own_width(["5 (2.1)", "13 (4.0)", "123 (45.0)", wide, "NE"], width=0.7)
    assert texts[2:4] == ["123 (45.0)", wide]  # they break, each in its own way
    assert abs(begins(texts[0], "(") - begins(texts[1], "(")) <= 0.5
    usable = 0.7 * 72 - 2 * tr_page().pad_side
    for text in (*texts[:2], texts[4]):
        assert em(text, "Times New Roman") / 100 <= usable
    texts = own_width(["5 (2.1)", "123 (45.0) " + "and a long explanation " * 9])
    assert texts[0] == "5 (2.1)"


def tr_page():
    return table_of(tr.Report(MIXED).theme("journal")).page


def test_values_that_fit_only_without_room_get_none():
    # Each is narrow enough, but not the widest head beside the widest bracket.
    values = ["12345 (1)", "5 (12.34)"]
    assert own_width(values, width=0.75) == values
    assert own_width(values, width=1.5) != values


def on_one_page(*columns):
    """The values of journal columns that share a page, and their usable widths."""
    row = {f"c{i}": values for i, values in enumerate(columns)}
    data = pd.DataFrame({"label": [*"xyz"][: len(columns[0])], **row})
    report = tr.one_page([tr.Report(data, row_labels="label")]).theme("journal")
    table = pages(report)[0].every[-1]
    usable = [(wide * 72 - 2 * table.page.pad_side) * 100 for wide in table.widths[1:]]
    rows = [row.cells[1:] for row in table.body[: len(columns[0])]]
    return [[cells[i].plain for cells in rows] for i in range(len(columns))], usable


def test_numbers_stay_on_one_line_before_their_brackets_line_up():
    one, other = ["12345 (1)", "5 (12.34)"], ["1234 (45.0)", "1234 (45.0)"]
    texts, usable = on_one_page(*[one] * 3, *[other] * 5)
    assert texts == [*[one] * 3, *[other] * 5]
    for values, most in zip(texts, usable, strict=True):
        assert max(em(text, "Times New Roman") for text in values) <= most + 1


def test_room_makes_no_word_of_a_journal_wider():
    # The warning "wider than the page" would be an error here.
    values = ["5 (2.1)", "13 (45.0) " + "and a long explanation " * 9]
    texts, _ = on_one_page(*[values] * 7)
    assert texts[0][0] == "5 (2.1)"


def test_a_mark_needs_room_too():
    data = pd.DataFrame({"label": [*"ab"], "a": ["5 (2.1)", "123 (45.0)"]})
    report = tr.Report(data, row_labels="label").theme("journal")
    report = report.cells(columns="a", width=0.775)
    assert column_a(report)[0][0] != "5 (2.1)"
    table = table_of(report.add_footnote("Note.", rows="a", columns="a"))
    marked = table.body[0].cells[1].plain
    assert marked.strip(SPACES) == "5 (2.1)a" and FIGURE not in marked


def test_on_a_full_journal_page_a_value_with_room_stays_on_one_line():
    values = ["5 (2.1)", "1234 (45.0)", "1 (12)"]
    ((first, wide, last), *_), (usable, *_) = on_one_page(*[values] * 11)
    assert em(wide, "Times New Roman") > usable  # the page is too narrow for it
    for text in (first, last):
        assert em(text, "Times New Roman") <= usable + 1
    assert last != "1 (12)"


def test_signs_behind_a_number_stay_before_its_bracket():
    values = ["6 (50.0)", "0.5* (0.1)", "1.25*** (0.3)", "45% (40 to 50)", "2† (1)"]
    texts, _ = in_a_journal([*values, "12"])
    at = [begins(text, " (") for text in texts[:5]]
    assert max(at) - min(at) <= 0.5
    wide = [in_digits(text, "Times New Roman") for text in texts]
    assert max(wide) - min(wide) <= 1


def test_a_journal_lines_up_decimal_commas():
    data = pd.DataFrame({"label": [*"xyz"], "a": [0.049, 12.25, 1234.5]})
    report = tr.Report(data, row_labels="label").theme("journal")
    points, _ = column_a(report)
    commas, _ = column_a(report.formats(decimal_mark=","))
    assert commas == [text.replace(".", ",") for text in points]
    data = data.assign(a=[0.049, 12, 3])  # Alone, "0,049" could be a thousand.
    report = tr.Report(data, row_labels="label").theme("journal")
    points, _ = column_a(report)
    commas, _ = column_a(report.formats(decimal_mark=","))
    assert commas == [text.replace(".", ",") for text in points]
    texts, _ = in_a_journal(["0,58", "0,002", "12,5"])
    at = [begins(text, ",") for text in texts]
    assert max(at) - min(at) <= 0.5


@pytest.mark.parametrize("name", ["Courier New", "Times New Roman"])
def test_a_mark_in_a_journal_moves_no_bracket(made, name):
    data = pd.DataFrame({"label": [*"abc"], "x": ["5 (2.1)", "123 (45.0)", "12 (3.0)"]})
    report = tr.Report(data, row_labels="label").theme(tr.Theme("journal").font(name))
    for row in ("b", "a"):
        report = report.add_footnote(f"About {row}.", rows=row, columns="x")
        with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
            words = file.pages[0].extract_words()
        at = [word["x0"] for word in words if word["text"].startswith("(")]
        assert at == pytest.approx([at[0]] * 3, abs=0.7)
        assert [w["text"] for w in words if "(2.1)" in w["text"]] == [
            "(2.1)" if row == "b" else "(2.1)a"
        ]


def test_only_centered_cells_of_a_journal_get_room():
    texts = ["5 (2.1)", "123 (45.0)", "12 (3.0)"]
    data = pd.DataFrame({"label": [*"abc"], "a": texts})
    report = tr.Report(data, row_labels="label").theme("journal")
    first, _, last = column_a(report.cells(rows="a", columns="a", align="left"))[0]
    assert first == "5 (2.1)" and last != "12 (3.0)"


def test_in_a_typewriter_font_the_room_of_a_journal_is_of_usual_spaces():
    theme = tr.Theme("journal").font("Courier New")
    data = pd.DataFrame({"label": [*"ab"], "a": ["5 (2.1)", "123 (45.0)"]})
    texts, _ = column_a(tr.Report(data, row_labels="label").theme(theme))
    assert texts == [f"{NBSP * 2}5 (2.1){NBSP}", "123 (45.0)"]


def test_a_column_of_plain_numbers_keeps_its_decimal_points_in_line():
    numbers = pd.DataFrame({"label": ["x", "y"], "a": [1.25, 10.5]})
    texts, _ = column_a(tr.Report(numbers).theme(font("Arial")))
    assert texts != ["1.25", "10.5"]


def test_centered_values_lose_the_spaces_that_lined_them_up():
    """`tabsummary` puts such spaces in front of stars and letters."""
    padded = pd.DataFrame({"label": ["x"], "a": ["1.2 (\u2007\u20043.1)*"]})
    report = tr.Report(padded, row_labels="label").theme(font("Arial"))
    assert column_a(report)[0][0].strip(NBSP) == "1.2 (3.1)*"


def test_stars_hang_behind_centered_values():
    """Centered with its stars, a value would stand left of the one above it."""
    starred = pd.DataFrame({"label": [*"xyz"], "a": ["2.1", "2.1*", "2.1***"]})
    report = tr.Report(starred, row_labels="label").theme(font("Arial"))
    none, one, three = column_a(report)[0]
    assert (none, one.strip(NBSP), three.strip(NBSP)) == tuple(starred["a"])
    room = [em(x[: x.index("2")], "Arial") for x in (one, three)]
    stars = [em("*", "Arial"), em("***", "Arial")]
    assert room == pytest.approx(stars, abs=em(NBSP, "Arial") / 2)
    assert "2.1***" in report.frame["a"].to_list()


def test_numbers_that_line_up_stay_on_one_line_in_a_narrow_window():
    data = pd.DataFrame({"Event": ["Any", "Rash"], "Drug": ["19 (22.1)", "3 (3.5)"]})
    page = tr.Report(data, row_labels="Event")._repr_html_()
    cell = page[: page.index("19 (22.1)")].rsplit("<", 1)[1]
    assert "white-space:pre" in cell and "pre-wrap" not in cell


def lined_up(*texts):
    return [text.replace(NBSP, "_") for text in align(texts, [0] * len(texts), len)]


def test_a_comma_stands_directly_behind_its_number():
    assert lined_up("(0.5, 2.5)", "(0.25, 2.25)") == ["(0.5, _2.5)_", "(0.25, 2.25)"]


def test_three_significant_figures_get_no_gaps_inside_brackets():
    # The decimals differ with the size, so their points stand nowhere in one line.
    times = "0.0132 (0.0116, 0.0148)", "0.976 (0.898, 1.05)", "138 (118, 157)"
    assert lined_up(*times) == [
        "__0.0132 (0.0116, 0.0148)",
        "__0.976_ (0.898, 1.05)___",
        "138_____ (118, 157)______",
    ]
    assert lined_up("(0.0996, 0.102)", "(0.541, 0.551)", "(1.19, 1.21)") == [
        "(0.0996, 0.102)",
        "(0.541, 0.551)_",
        "(1.19, 1.21)___",
    ]


def test_percentages_and_fixed_decimals_still_line_up():
    assert lined_up("5 (12.5)", "40 (100)", "13 (32.5)") == [
        "_5 (_12.5)",
        "40 (100)__",
        "13 (_32.5)",
    ]
    assert lined_up("75.2 (8.59)", "162.8 (12.77)") == [
        "_75.2 (_8.59)",
        "162.8 (12.77)",
    ]
    # Three significant figures print no 0.0.
    assert lined_up("54 (0.0)", "74 (14.4)", "7 (1.44)")[0] == "54 (_0.0)_"


def test_significant_figures_in_sections_get_no_gaps_either():
    texts = ["0.0132 (0.00248)", "0.976 (0.122)", "138 (30.5)", "2500 (447)"]
    data = pd.DataFrame({"g": list("abcd"), "label": ["Mean (SD)"] * 4, "x": texts})
    report = tr.Report(told(data, ["mean sd"] * 4, row_groups="g"))
    assert [text.strip("_").split("(")[1].rstrip("_") for text in cells(report)] == [
        *("0.00248)", "0.122)", "30.5)", "447)")
    ]


@pytest.mark.parametrize("name", ["Courier New", "Arial"])
def test_a_footnote_mark_stands_at_its_number_and_the_numbers_stay_in_line(made, name):
    data = pd.DataFrame(
        {"stat": ["Mean (SD)", "Median", "n"], "drug": ["75.2 (8.59)", "77.0", "84"]}
    )
    report = tr.Report(data, row_labels="stat").theme(font(name))
    report = report.cells(columns="drug", align="decimal")
    for row in ("Median", "Mean (SD)", "n"):
        report = report.add_footnote(f"About {row}.", rows=row, columns="drug")
        with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
            words = file.pages[0].extract_words()
        at = {w["text"][:2]: w["x0"] for w in words if w["text"][0].isdigit()}
        # In Arial the spaces alone leave half a point, also without a mark.
        assert [at["77"], at["84"]] == pytest.approx([at["75"]] * 2, abs=0.7)
    text = re.sub(r"<[^>]*>", "", report._repr_html_())
    for value in ("75.2 (8.59)a", "77.0b", "84c"):
        assert value in repr(report).translate(SMALL) and value in text


SMALL = str.maketrans("\u1d43\u1d47\u1d9c", "abc")


@pytest.mark.parametrize("theme", ["clinical", "journal"])
@pytest.mark.parametrize("word", ["reference", "Reference"])
def test_the_reference_of_a_model_is_no_text_column(theme, word):
    data = pd.DataFrame({"row": ["no", "yes"], "x": [word, "2.02 (1.08, 3.78)"]})
    table = table_of(tr.Report(data, row_labels="row").theme(theme))
    assert table.header[-1].cells[1].look.align == "center"


@pytest.mark.parametrize("half", ["(19.00, NE)", "(19.00; NR)", "(19.00 to NE)"])
def test_an_interval_without_an_upper_limit_moves_no_other_cell(half):
    whole = re.sub("N[ER]", "20.00", half)
    others = [
        "12.40",
        whole.replace("19", "14"),
        whole.replace("19", "7"),
        "26.8 (12.1)",
    ]

    def begins(text):
        return align([text, *others], [0] * 5, len)

    with_half, with_whole = begins(half), begins(whole)
    assert [text.rstrip(NBSP) for text in with_half[1:]] == [
        text.rstrip(NBSP) for text in with_whole[1:]
    ]
    assert with_half[0].startswith("(19.00")


def test_a_side_for_all_cells_leaves_the_row_labels():
    """A row label is no cell: ``row_labels(align=)`` is for its side."""
    data = pd.DataFrame({"g": ["Sex", "Sex"], "l": ["F", "Male"], "Drug": ["1", "22"]})
    for layout in ("compact", "tabular"):
        report = tr.Report(data, row_labels="l", row_groups="g", layout=layout)
        now = str(report.cells(align="right")).split("\n")
        labels = [line.index("F") for line in now if "F " in line]
        males = [line.index("Male") for line in now if "Male" in line]
        assert labels == males, layout
        ends = {len(line.rstrip()) for line in now if line.rstrip()[-1:] in ("1", "2")}
        assert len(ends) == 1, layout


def test_a_side_for_a_row_leaves_its_label():
    data = pd.DataFrame({"l": ["F", "Male"], "Drug": ["1", "22"]})
    now = str(tr.Report(data, row_labels="l").cells(rows="F", align="right"))
    assert [line[0] for line in now.split("\n") if "1" in line] == ["F"]


def test_a_side_for_the_named_column_of_row_labels_moves_them():
    data = pd.DataFrame({"l": ["F", "Male"], "Drug": ["1", "22"]})
    now = str(tr.Report(data, row_labels="l").cells(columns="l", align="right"))
    assert "   F" in now


def test_bold_for_all_cells_still_means_the_row_labels_too():
    data = pd.DataFrame({"l": ["F", "Male"], "Drug": ["1", "22"]})
    made = tr.Report(data, row_labels="l").cells(bold=True, align="right")
    assert looks(made, "bold") == [[True, True], [True, True]]


def test_a_side_for_some_rows_also_moves_a_column_that_joins_two():
    class Listing:
        def __tabreport__(self, **words):
            data = pd.DataFrame(
                {"id": ["1", "2"], "soc": ["Heart", "Skin"], "term": ["Angina", "Rash"]}
            )
            return {"data": data, "joined": {"event": ["soc", "term"]}}

    report = tr.Report(Listing()).cells(rows={"id": "2"}, align="right")
    first, second = (row.cells[-1].look.align for row in table_of(report).body)
    assert (first, second) == ("left", "right")
