"""Cases at the edge, each found by a reviewer of the finished package."""

import datetime as dt
import io
from decimal import Decimal

import pandas as pd
import polars as pl
import pytest
from openpyxl import load_workbook
from seen import column_headers, notes, texts

import tabreport as tr
from tabreport._conditions import rows_of
from tabreport._formats.xlsx import _name
from tabreport._numbers import as_said, journal_p, printed_again


def by_sex():
    return pd.DataFrame(
        {
            "stat": ["n", "Mean", "n", "Mean"],
            "placebo": ["53", "76.3", "33", "73.4"],
            "drug": ["55", "75.6", "41", "74.1"],
            "SEX": ["F", "F", "M", "M"],
        }
    )


def pages(report):
    return [leaf.values for leaf in report._ready()[0].says.leaves]


def sheet(report):
    out = io.BytesIO()
    report.save(out, format="xlsx")
    return load_workbook(out).worksheets[0]


# ---- texts() ----------------------------------------------------------------


def test_all_texts_change_at_the_same_time():
    report = tr.Report(by_sex(), row_labels="stat", pages="SEX")
    with pytest.raises(tr.ReportError, match="'F' would print as 'M'"):
        repr(report.replace_text({"F": "M", "M": "F"}))
    grades = tr.Report(pd.DataFrame({"grade": ["1", "2", "3"]}))
    assert texts(grades.replace_text({"1": "2", "2": "3", "3": "4"})) == [
        ["2"],
        ["3"],
        ["4"],
    ]


def test_a_swap_reaches_notes():
    noted = tr.Report(by_sex()).add_footnote("One.").add_footnote("Two.")
    assert notes(noted.replace_text({"One.": "Two.", "Two.": "One."})) == [
        "Two.",
        "One.",
    ]


def test_a_second_call_writes_the_old_text_again():
    report = tr.Report(pd.DataFrame({"grade": ["1"]})).replace_text({"1": "2"})
    assert texts(report.replace_text({"1": "3"})) == [["3"]]
    with pytest.raises(tr.ReportError, match="'2' is only the new text of '1'"):
        texts(report.replace_text({"2": "3"}))


def test_a_text_is_changed_only_as_a_whole():
    report = tr.Report(pd.DataFrame({"a": ["Rash", "Rash and fever"]}))
    assert texts(report.replace_text({"Rash": "Skin"})) == [
        ["Skin"],
        ["Rash and fever"],
    ]


def test_two_pages_never_become_one():
    report = tr.Report(by_sex(), row_labels="stat", pages="SEX")
    with pytest.raises(tr.ReportError, match="'F' and 'M' would both print as 'All'"):
        repr(report.replace_text({"F": "All", "M": "All"}))
    dose = pd.DataFrame({"a": ["x", "y"], "DOSE": [0.25, 0.3]})
    with pytest.raises(tr.ReportError, match=r"'0.25' and '0.3' would both"):
        repr(tr.Report(dose, pages="DOSE").precision(".1f", columns="DOSE"))


def test_spaces_around_a_page_value_make_no_page():
    data = by_sex().assign(SEX=["F", "F ", " F", "M"])
    assert pages(tr.Report(data, pages="SEX")) == [{"SEX": "F"}, {"SEX": "M"}]


def test_a_row_keeps_its_name_and_a_column_has_its_header_too():
    data = pd.DataFrame({"term": ["Rash", "Fever"], "a": ["1", "2"], "b": ["3", "4"]})
    report = tr.Report(data, row_labels="term").replace_text({"Rash": "Rash (all)"})
    assert texts(report.cells(rows="Rash", columns="a", text="9"))[0][1] == "9"
    assert "Note." in notes(report.add_footnote("Note.", rows="Rash"))[0]
    texts(report.borders("above", rows="Rash"))
    with pytest.raises(tr.ReportError, match="only the new text of 'Rash'"):
        texts(report.cells(rows="Rash (all)", columns="a", text="9"))
    renamed = report.column_headers({"a": "Alpha", "b": "B"})
    for name in ("a", "Alpha"):
        assert texts(renamed.cells(columns=name, text="9"))[0][1] == "9"


# ---- cells() ----------------------------------------------------------------


def test_a_hidden_column_can_be_shown_again():
    report = tr.Report(pd.DataFrame({"a": ["x"], "b": ["y"]}))
    hidden = report.cells(columns="b", visible=False)
    assert column_headers(hidden) == [["a"]]
    assert column_headers(hidden.cells(columns="b", visible=True)) == [["a", "b"]]


def test_when_looks_at_the_data_and_not_at_a_changed_text():
    for values in ([3.775, 60.0], ["3.775", "60"]):
        report = tr.Report(pd.DataFrame({"a": values})).cells(columns="a", text="99")
        assert texts(report.cells(when=">=50", text="hit")) == [["99"], ["hit"]]


def test_rows_and_when_together_mean_both():
    data = pd.DataFrame({"g": ["x", "y"], "a": [60, 70]})
    report = tr.Report(data, row_labels="g").cells(rows="x", when=">=50", text="hit")
    assert texts(report) == [["x", "hit"], ["y", "70"]]


@pytest.mark.parametrize(
    ("when", "text", "hit"),
    [
        ("<0.001", "<0.001", True),
        ("<=0.001", "<0.001", True),
        (">0.999", ">0.999", True),
        ("<0", "-2.5", True),
        (">0", "\u22122.5", False),
        (">=1,000", "1,234", True),
        (">=1,000", "999", False),
        (">2", "1,234", True),
        ("zero", "0", True),
        ("zero", "0 (0.0)", True),
        ("zero", "0 (0)", True),
        ("zero", "0 ( 0.00%)", True),
        ("zero", "0 (1.2)", False),
        ("zero", "0 (0, 9)", False),
        ("zero", "0.0", False),
        ("zero", "0.5 (1)", False),
        ("zero", "-2.5", False),
    ],
)
def test_a_condition_reads_text(when, text, hit):
    data = pd.DataFrame({"a": [text]})
    report = tr.Report(data).cells(columns="a", when=when, text="hit")
    assert texts(report) == [["hit" if hit else text]]


COUNTS = {
    "row": ["Headache", "Rash", "Minimum"],
    "level": [0, 1, 0],
    "n": [-2, 0, 0],
    "some": [7.0, 0.0, None],  # pandas makes whole numbers with a gap to floats.
    "mean": [1.5, 0.0, 0.0],
    "drug": ["5 (9.1)", "0 (0.0)", "0"],
}


@pytest.mark.parametrize("library", [pd, pl])
def test_zero_needs_a_place_in_a_data_frame(library):
    report = tr.Report(
        library.DataFrame(COUNTS),
        row_labels="row",
        indent="level",
        columns=["n", "some", "mean", "drug"],
    )
    with pytest.raises(tr.ReportError, match=r'columns=.*when="zero"'):
        texts(report.cells(when="zero", text="-"))
    rash = report.cells(rows="Rash", when="Zero", text="-")
    assert texts(rash)[1] == ["Rash", "-", "-", "0", "-"]
    assert texts(rash)[-1] == ["Minimum", "0", "", "0", "0"]
    every = ["n", "some", "mean", "drug"]
    shown = report.column_headers({"row": "Row", **{name: name for name in every}})
    named = texts(shown.cells(columns=every, when="zero", text="-"))
    assert named == [
        ["Headache", "-2", "7", "1.5", "5 (9.1)"],
        ["Rash", "-", "-", "0", "-"],
        [""],
        ["Minimum", "-", "", "0", "-"],
    ]


def test_rows_by_value_take_missing_in_a_list_and_a_number_as_text():
    assert rows_of("a", ["x", None, "y"], ["x", None], "s") == [True, True, False]
    assert rows_of("a", [0, 1, 2], "0", "s") == [True, False, False]
    assert rows_of("a", [0.5, 1.0], ["1"], "s") == [False, True]


def test_the_header_of_the_rows_is_no_row():
    data = pd.DataFrame({"sex": ["Women", "Men"], "n": ["1", "2"]})
    report = tr.Report(data, row_labels="sex").row_labels(header="Sex")
    with pytest.raises(tr.ReportError) as found:
        repr(report.add_footnote("x", rows="sex"))
    assert "write columns='sex'" in str(found.value)
    assert "rows=['Women', 'Men']" in str(found.value)
    assert "Sex\u1d43" in repr(report.add_footnote("x", columns="sex"))
    assert "Men\u1d43" in repr(report.add_footnote("x", rows=["Women", "Men"]))


def test_capitals_that_fit_two_rows_stop():
    report = tr.Report(pd.DataFrame({"t": ["RASH", "Rash"], "a": ["1", "2"]}))
    with pytest.raises(tr.ReportError, match="there is no row 'rash'"):
        repr(report.cells(rows="rash", bold=True))


# ---- numbers ----------------------------------------------------------------


def test_the_right_number_of_a_cell_gets_the_decimals():
    def again(text, stats, **wanted):
        return printed_again([text], [stats], wanted)[0]

    both = {"percent": 13.2, "n": 13}
    assert again("13 (13.2)", both, percent=".2f") == "13 (13.20)"
    assert again("13 (13.0)", {"percent": 13.0, "n": 13}, percent=".2f") == "13 (13.00)"
    pandas = {"percent": 13.0, "n": 13.0}
    assert again("13 (13.0)", pandas, percent=".2f") == "13 (13.00)"
    assert again("5 (5)", {"n": 5, "percent": 5.4}, percent=".1f") == "5 (5.4)"


@pytest.mark.parametrize(
    ("value", "spec", "printed"),
    [
        (0.125, ".2", "0.13"),
        (0.125, ".2g", "0.13"),
        (0.125, ".2f", "0.13"),
        (0.00125, ".1%", "0.1%"),
        (0.00125, ".2%", "0.13%"),
        (0.125, ".2e", "1.25e-01"),
        (0.125, ".1e", "1.3e-01"),
        (5e-324, ".2e", "4.94e-324"),
        (-0.001, "08.2f", "0000.00"),
        (-0.01, "08.2f", "-0000.01"),
    ],
)
def test_halves_are_rounded_away_from_zero_in_every_format(value, spec, printed):
    assert as_said(value, spec) == printed


def test_a_p_value_of_exactly_a_tenth_has_two_decimals():
    assert [journal_p(p) for p in (0.1, 0.0999, 0.001, 0.0009)] == [
        "0.10",
        "0.100",
        "0.001",
        "<0.001",
    ]


def test_no_number_prints_with_an_exponent():
    data = pd.DataFrame({"p": [1e-05, 3e-09, 0.5, 1e20]})
    assert texts(tr.Report(data)) == [
        ["0.00001"],
        ["0.000000003"],
        ["0.5"],
        ["100000000000000000000"],
    ]
    assert isinstance(sheet(tr.Report(data))["A2"].value, float)


def test_decimal_objects_are_numbers():
    data = pd.DataFrame({"a": [Decimal("1.25"), None, Decimal("1E+2")]})
    assert texts(tr.Report(data)) == [["1.25"], [""], ["100"]]
    assert texts(tr.Report(data).precision(".1f")) == [["1.3"], [""], ["100.0"]]


def test_midnight_in_a_time_zone_is_a_time():
    zone = dt.timezone(dt.timedelta(hours=2))
    data = pd.DataFrame({"a": [dt.datetime(2026, 1, 2, tzinfo=zone)]})
    assert texts(tr.Report(data)) == [["2026-01-02 00:00:00+02:00"]]


# ---- n= ---------------------------------------------------------------------


def of_sexes(n):
    report = tr.Report(by_sex(), row_labels="stat", pages="SEX")
    return report.column_headers({"placebo": "Placebo", "drug": "Drug"}, n=n)


def numbers(report):
    return dict(report._ready()[0].says.n)


@pytest.mark.parametrize("turned", [False, True])
def test_the_number_of_a_page_wins_over_that_of_every_page(turned):
    n = {("all", "Placebo"): 86, ("F", "Placebo"): 53, ("all", "Drug"): 96}
    n = dict(reversed(n.items())) if turned else n
    assert numbers(of_sexes(n)) == {
        "placebo": ("(N=53)", "(N=86)"),
        "drug": ("(N=96)", "(N=96)"),
    }


def test_a_page_that_is_called_all_is_only_that_page():
    data = by_sex().assign(SEX=["all", "all", "M", "M"])
    report = tr.Report(data, row_labels="stat", pages="SEX", columns=["placebo"])
    names = {"placebo": "Placebo"}
    with pytest.raises(tr.ReportError, match=r"no number for \('M', 'Placebo'\)"):
        repr(report.column_headers(names, n={("all", "Placebo"): 86}))
    both = {("all", "Placebo"): 86, ("M", "Placebo"): 33}
    done = report.column_headers(names, n=both)
    assert numbers(done) == {"placebo": ("(N=86)", "(N=33)")}


def test_a_page_without_a_number_stops():
    n = {("F", "Placebo"): 53, ("F", "Drug"): 55, ("M", "Placebo"): 33}
    with pytest.raises(tr.ReportError, match=r"no number for \('M', 'Drug'\)"):
        repr(of_sexes(n))


def test_a_table_of_counts_has_a_number_for_the_page_of_missing_values():
    data = by_sex().assign(SEX=["F", "F", None, None])
    counts = pd.DataFrame(
        {"SEX": ["F", None], "TRT": ["Placebo", "Placebo"], "N": [53, 33]}
    )
    report = tr.Report(data, row_labels="stat", pages="SEX", columns=["placebo"])
    report = report.column_headers({"placebo": "Placebo"}, n=counts)
    assert numbers(report) == {"placebo": ("(N=53)", "(N=33)")}


def test_a_table_of_counts_can_have_the_groups_in_its_index():
    subjects = pd.DataFrame({"id": [1, 2, 3], "T": ["Placebo", "Drug", "Drug"]})
    counts = subjects.groupby("T").agg(n=("id", "nunique"))
    report = tr.Report(by_sex()[["placebo", "drug"]])
    names = {"placebo": "Placebo", "drug": "Drug"}
    done = report.column_headers(names, n=counts)
    assert numbers(done) == {"placebo": ("(N=1)",), "drug": ("(N=2)",)}


def test_an_empty_table_with_pages():
    report = tr.Report(
        by_sex().iloc[:0], row_labels="stat", pages="SEX", columns=["placebo"]
    )
    done = report.title("Events {SEX}").column_headers(
        {"placebo": "Placebo"}, n={("F", "Placebo"): 53}
    )
    assert "No data" in repr(done)
    assert "SEX" not in repr(done)
    assert "N=" not in repr(done)


# ---- values, files and Excel ------------------------------------------------


def test_saved_values_say_the_page_and_its_numbers():
    n = {("F", "Placebo"): 53, ("M", "Placebo"): 33}
    report = tr.Report(
        by_sex()[["stat", "placebo", "SEX"]], row_labels="stat", pages="SEX"
    )
    report = report.column_headers({"placebo": "Placebo"}, n=n)
    wanted = [["(N=53)"], ["53"], ["76.3"], ["(N=33)"], ["33"], ["73.4"]]
    first = ["SEX: F", "n", "Mean", "SEX: M", "n", "Mean"]
    for one in (report, report.title("Events, {SEX}")):
        assert one.frame.iloc[:, 0].tolist() == first
        assert one.frame[["Placebo"]].to_numpy().tolist() == wanted


def test_two_page_columns_are_two_values():
    data = by_sex().assign(REGION="EU")
    out = tr.Report(data, pages=["SEX", "REGION"], columns=["placebo"]).column_headers(
        {"placebo": "P"}
    )
    assert "SEX: F, REGION: EU" in repr(out)
    book = io.BytesIO()
    out.save(book, format="xlsx")
    assert load_workbook(book).sheetnames == ["F, EU", "M, EU"]


def test_a_sheet_name_has_no_apostrophe_at_its_ends():
    table = tr.Report(by_sex()).title("'Events'")._ready()[0].pages()[0]
    assert _name(table, set()) == "Events"
    long = tr.Report(by_sex()).title("Subjects of the 'first group' and all")
    assert _name(long._ready()[0].pages()[0], set())[-1] != "'"


def test_a_label_in_excel_is_text():
    data = pd.DataFrame({"term": ["x"], "2026": ["7"]})
    page = sheet(tr.Report(data, row_labels="term"))
    assert [page["B1"].value, page["B2"].value] == ["2026", 7]


def test_the_same_mark_stands_once_on_a_cell():
    report = tr.Report(pd.DataFrame({"a": ["x"], "b": ["y"]}), row_labels="a")
    report = report.add_footnote("Same.", rows="x").add_footnote("Same.", rows="x")
    assert len(notes(report)) == 1
    assert texts(report)[0][0].count("a") == 1


# ---- wrong inputs -----------------------------------------------------------

TABLE = pd.DataFrame({"a": ["x"], "lvl": [0]})


@pytest.mark.parametrize(
    ("call", "message"),
    [
        (lambda: tr.Report(TABLE["a"]), "one column. Write df\\[\\['a'\\]\\]"),
        (lambda: tr.Report(TABLE, row_labels=["a"]), "row_labels= is the name of one"),
        (lambda: tr.Report(TABLE, row_labels=0), "row_labels= is the name of one"),
        (lambda: tr.Report(TABLE, indent=1), "indent= is the name of one"),
        (lambda: tr.Report(TABLE, indent=["lvl"]), "indent= is the name of one"),
        (
            lambda: tr.Report(TABLE).borders(["above"]),
            "borders\\(\\): there is no line",
        ),
        (lambda: tr.Report(TABLE).pipe(5), "pipe\\(\\) takes a function"),
        (lambda: tr.Report(TABLE).save(io.BytesIO(), format=0), "format=0"),
        (lambda: tr.Report(TABLE).save(io.StringIO(), format="html"), "io.BytesIO"),
        (lambda: tr.Report("\x00"), "null"),
        (lambda: tr.Report(TABLE.assign(lvl=0.5), indent="lvl"), "whole numbers"),
        (lambda: tr.Report(TABLE.assign(lvl=-1), indent="lvl"), "whole numbers"),
        (lambda: tr.Report(TABLE.assign(lvl=11), indent="lvl"), "value 11 in row 1"),
        (lambda: tr.Report(TABLE.assign(lvl=None), indent="lvl"), "no value in row 1"),
        (
            lambda: tr.Report(
                pd.DataFrame({"t": ["a", "b"], "l": [10, None]}), indent="l"
            ),
            "no value in row 2",
        ),
    ],
)
def test_a_wrong_input_says_what_to_write(call, message):
    with pytest.raises(tr.ReportError, match=message):
        call()


def test_the_known_words_of_a_report_have_no_self():
    with pytest.raises(tr.ReportError) as error:
        tr.Report(TABLE, zzzz=1)
    assert "'self'" not in str(error.value)
