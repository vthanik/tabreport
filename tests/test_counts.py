"""The number of subjects below the labels: ``column_headers(n=)``."""

import io
import re

import pandas as pd
import pdfplumber
import polars as pl
import pytest
from readers import docx_parts
from seen import column_headers, labels, pages

import tabreport as tr

SUBJECTS = pd.DataFrame(
    [
        ("Placebo", "F", "Asia"),
        ("Placebo", "F", "Europe"),
        ("Placebo", "M", "Asia"),
        ("Drug", "F", "Asia"),
        ("Drug", "M", "Asia"),
        ("Drug", "M", "Europe"),
        ("Drug", "M", "Europe"),
    ],
    columns=["TRT01A", "SEX", "REGION"],
)


class Counted:
    """Subject data of another package. It writes down what it was asked."""

    def __init__(self, by="TRT01A"):
        self.by, self.asked = by, []

    def __counts__(self, columns):
        self.asked.append(dict(columns))
        named = {self.by if k == "by" else k: v for k, v in columns.items()}
        if unknown := set(named) - set(SUBJECTS):
            raise KeyError(f"no column {unknown.pop()}")
        if named[self.by] not in set(SUBJECTS[self.by]):
            raise ValueError(f"{named[self.by]!r} is no treatment")
        same = (SUBJECTS[name] == value for name, value in named.items())
        return int(pd.concat(list(same), axis=1).all(axis=1).sum())


def flat(**words):
    data = {"stat": ["n", "Mean"], "p": ["3", "61"], "d": ["4", "63"]}
    return tr.Report(pd.DataFrame(data), row_labels="stat", **words)


def paged(*names, rows=(("F",), ("M",))):
    data = [(*row, "n", "3", "4") for row in rows]
    frame = pd.DataFrame(data, columns=[*names, "stat", "p", "d"])
    return tr.Report(frame, row_labels="stat", pages=[*names])


BOTH = {"p": "Placebo", "d": "Drug"}
MILD = {
    "Placebo": {"p1": "Mild", "p2": "Severe"},
    "Drug": {"d1": "Mild", "d2": "Severe"},
}


def severity(**words):
    data = {"term": ["Rash"], "p1": ["1"], "p2": ["2"], "d1": ["3"], "d2": ["4"]}
    report = tr.Report(pd.DataFrame(data), row_labels="term")
    return report.column_headers(MILD, **words)


def numbers(report):
    """The labels of each page, without the one of the row labels."""
    return [
        [c.plain for row in t.header if row.kind != "section" for c in row.cells[1:]]
        for t in pages(report)
    ]


# ---- subject data of another package ----------------------------------------


def test_subject_data_count_each_label():
    people = Counted()
    assert numbers(flat().column_headers(BOTH, n=people)) == [
        ["Placebo\nN=3", "Drug\nN=4"]
    ]
    assert people.asked == [{"by": "Placebo"}, {"by": "Drug"}]


def test_subject_data_count_again_on_each_page():
    people = Counted()
    assert numbers(paged("SEX").column_headers(BOTH, n=people)) == [
        ["Placebo\nN=2", "Drug\nN=1"],
        ["Placebo\nN=1", "Drug\nN=3"],
    ]
    assert {"by": "Placebo", "SEX": "F"} in people.asked
    two = paged("REGION", "SEX", rows=[("Asia", "F"), ("Europe", "M")])
    assert numbers(two.column_headers(BOTH, n=Counted())) == [
        ["Placebo\nN=1", "Drug\nN=1"],
        ["Placebo\nN=0", "Drug\nN=2"],
    ]


def test_the_name_of_the_column_is_tried_if_the_label_is_a_nicer_one():
    data = pd.DataFrame({"stat": ["n"], "Placebo": ["3"], "Drug": ["4"]})
    report = tr.Report(data, row_labels="stat")
    report = report.column_headers(
        {"Placebo": "Control", "Drug": "New drug"}, n=Counted()
    )
    assert numbers(report) == [["Control\nN=3", "New drug\nN=4"]]


def test_the_number_stands_below_the_highest_label_that_has_one():
    assert numbers(severity(n=Counted())) == [
        ["Placebo\nN=3", "Drug\nN=4", "Mild", "Severe", "Mild", "Severe"]
    ]
    # The words over both are no treatment, so the labels below them are asked.
    report = flat().column_headers({"Treatment": BOTH}, n=Counted())
    assert numbers(report) == [["Treatment", "Placebo\nN=3", "Drug\nN=4"]]


def test_a_label_that_is_no_treatment_stops():
    report = flat().column_headers({"p": "Placebo", "d": "P-value"}, n=Counted())
    with pytest.raises(tr.ReportError, match="'P-value' is no treatment") as error:
        pages(report)
    assert "second .column_headers() without n=" in str(error.value)
    # As the message says.
    report = flat().column_headers({"p": "Placebo"}, n=Counted())
    report = report.column_headers({"d": "P-value"})
    assert numbers(report) == [["Placebo\nN=3", "P-value"]]


def test_a_page_column_that_the_subject_data_do_not_have_stops():
    report = paged("PARAM").column_headers(BOTH, n=Counted())
    with pytest.raises(tr.ReportError, match="no column PARAM"):
        pages(report)


# ---- a dictionary -----------------------------------------------------------


@pytest.mark.parametrize(
    "n",
    [
        {"Placebo": 86, "Drug": 96},
        {"p": 86, "d": 96},
        {("Placebo",): 86, ("Drug",): 96.0},
    ],
)
def test_a_dictionary_by_label_or_by_column(n):
    report = flat().column_headers(BOTH, n=n)
    assert numbers(report) == [["Placebo\nN=86", "Drug\nN=96"]]


def test_a_dictionary_for_labels_over_columns():
    top = {"Placebo": 86, "Drug": 96}
    assert numbers(severity(n=top))[0][:2] == ["Placebo\nN=86", "Drug\nN=96"]
    # "Mild" stands twice, so the label over it is part of the name.
    low = {("Placebo", "Mild"): 1, ("Placebo", "Severe"): 2}
    low |= {("Drug", "Mild"): 3, ("Drug", "Severe"): 4}
    assert numbers(severity(n=low)) == [
        [
            *("Placebo", "Drug"),
            *("Mild\nN=1", "Severe\nN=2", "Mild\nN=3", "Severe\nN=4"),
        ]
    ]
    with pytest.raises(tr.ReportError, match="no number for"):
        pages(severity(n={"Mild": 5, "Severe": 6}))


def test_a_dictionary_with_pages():
    n = {("F", "Placebo"): 53, ("F", "Drug"): 55, ("M", "Placebo"): 33, ("M", "d"): 41}
    assert numbers(paged("SEX").column_headers(BOTH, n=n)) == [
        ["Placebo\nN=53", "Drug\nN=55"],
        ["Placebo\nN=33", "Drug\nN=41"],
    ]
    same = {("all", "Placebo"): 86, ("all", "Drug"): 96}
    want = [["Placebo\nN=86", "Drug\nN=96"]] * 2
    assert numbers(paged("PARAM").column_headers(BOTH, n=same)) == want


def test_all_for_only_one_of_two_page_columns():
    report = paged("SEX", "PARAM", rows=[("F", "ALT"), ("F", "AST"), ("M", "ALT")])
    n = {("F", "all", "Placebo"): 1, ("F", "all", "Drug"): 2}
    n |= {("M", "all", "Placebo"): 3, ("M", "all", "Drug"): 4}
    assert numbers(report.column_headers(BOTH, n=n)) == [
        ["Placebo\nN=1", "Drug\nN=2"],
        ["Placebo\nN=1", "Drug\nN=2"],
        ["Placebo\nN=3", "Drug\nN=4"],
    ]


@pytest.mark.parametrize(
    ("n", "message"),
    [
        ({"Placebo": 86, "Drug": 96}, r"no page for 'Placebo'.*\('F', 'Placebo'\)"),
        ({("F", "Placebo"): 1, ("F", "Drug"): 2}, r"no number for \('M', 'Placebo'\)"),
        ({("all", "Placebo"): 86}, r"no number for \('F', 'Drug'\)"),
        (
            {("all", "Placebo"): 1, ("all", "Drug"): 2, ("X", "Drug"): 3},
            r"a number for \('X', 'Drug'\).*2 pages",
        ),
    ],
)
def test_wrong_keys_with_pages(n, message):
    with pytest.raises(tr.ReportError, match=message):
        pages(paged("SEX").column_headers(BOTH, n=n))


@pytest.mark.parametrize(
    ("n", "message"),
    [
        ({"Placebo": 86}, "no number for 'Drug'"),
        ({"Placebo": 86, "Drug": 96, "Drugg": 1}, "'Drugg'.*Did you mean 'Drug'"),
        ({"Placebo": 86, "Drug": "96"}, "whole numbers.*'96'"),
        ({"Placebo": 86, "Drug": 9.5}, r"whole numbers.*9\.5"),
        ({"Placebo": 86, "Drug": -1}, "whole numbers.*-1"),
        ({"Placebo": 86, "Drug": True}, "whole numbers.*True"),
        (86, "needs a number for each header"),
    ],
)
def test_wrong_numbers(n, message):
    with pytest.raises(tr.ReportError, match=message):
        pages(flat().column_headers(BOTH, n=n))


# ---- a table of counts ------------------------------------------------------


def test_a_table_of_counts():
    want = [["Placebo\nN=3", "Drug\nN=4"]]
    by_arm = SUBJECTS.groupby("TRT01A")
    for n in (
        by_arm.size(),
        by_arm.size().reset_index(name="subjects"),
        SUBJECTS["TRT01A"].value_counts(),
        pl.from_pandas(SUBJECTS).group_by("TRT01A").len(),
    ):
        assert numbers(flat().column_headers(BOTH, n=n)) == want


@pytest.mark.parametrize("order", [["SEX", "TRT01A"], ["TRT01A", "SEX"]])
def test_a_table_of_counts_with_pages(order):
    want = [["Placebo\nN=2", "Drug\nN=1"], ["Placebo\nN=1", "Drug\nN=3"]]
    report = paged("SEX").column_headers(BOTH, n=SUBJECTS.groupby(order).size())
    assert numbers(report) == want
    counts = pl.from_pandas(SUBJECTS).group_by(order).len()
    assert numbers(paged("SEX").column_headers(BOTH, n=counts)) == want


def test_a_table_of_counts_may_have_more_groups_than_the_report():
    data = pd.DataFrame({"stat": ["n"], "p": ["3"]})
    report = tr.Report(data, row_labels="stat").column_headers(
        {"p": "Placebo"}, n=SUBJECTS.groupby("TRT01A").size()
    )
    assert numbers(report) == [["Placebo\nN=3"]]


def test_wrong_tables_of_counts():
    with pytest.raises(tr.ReportError, match=r"no column 'SEX'.*groupby"):
        by_arm = SUBJECTS.groupby("TRT01A").size()
        pages(paged("SEX").column_headers(BOTH, n=by_arm))
    # The subjects themselves are not counted here.
    with pytest.raises(tr.ReportError, match="one row for each group"):
        pages(flat().column_headers(BOTH, n=SUBJECTS))
    with pytest.raises(tr.ReportError, match="one row for each group"):
        pages(flat().column_headers(BOTH, n=SUBJECTS.assign(AGE=60)))
    twice = pd.DataFrame({"arm": ["Placebo", "Placebo"], "n": [1, 2]})
    with pytest.raises(tr.ReportError, match="two rows for Placebo"):
        pages(flat().column_headers(BOTH, n=twice))


# ---- the text, and none -----------------------------------------------------


def test_another_text_and_no_number():
    n = {"Placebo": 86, "Drug": 1096}
    report = flat().column_headers(BOTH, n=n)
    assert numbers(report.column_headers(n_text="{n} subjects")) == [
        ["Placebo\n86 subjects", "Drug\n1096 subjects"]
    ]
    assert numbers(report.column_headers(n=False)) == [["Placebo", "Drug"]]
    # Shown again.
    again = report.column_headers(n=False).column_headers(n=n)
    assert numbers(again) == numbers(report)
    with pytest.raises(tr.ReportError, match=r"n_text=.*\{n\}"):
        report.column_headers(n_text="subjects")


def test_a_number_for_each_call():
    report = flat().column_headers({"p": "Placebo"}, n={"Placebo": 86})
    report = report.column_headers({"d": "Drug"}, n={"Drug": 96})
    assert numbers(report) == [["Placebo\nN=86", "Drug\nN=96"]]


def test_the_column_of_the_row_labels_has_no_number():
    report = flat().column_headers(BOTH, n=Counted()).row_labels(header="Statistic")
    assert column_headers(report) == [["Statistic", "Placebo\nN=3", "Drug\nN=4"]]


def test_a_column_without_a_text_has_its_number_by_its_name():
    report = flat().column_headers({"p": "", "d": "Drug"}, n={"p": 86, "Drug": 96})
    assert numbers(report) == [["N=86", "Drug\nN=96"]]


def test_a_page_with_a_missing_value():
    data = pd.DataFrame(
        {"SEX": ["F", None], "stat": ["n"] * 2, "p": ["3", "1"], "d": ["4", "0"]}
    )
    n = {("F", "Placebo"): 3, ("F", "Drug"): 4}
    n |= {("Missing", "Placebo"): 1, ("Missing", "Drug"): 0}
    report = tr.Report(data, row_labels="stat", pages="SEX")
    assert numbers(report.column_headers(BOTH, n=n))[1] == [
        "Placebo\nN=1",
        "Drug\nN=0",
    ]


def test_no_rows_and_a_number():
    report = flat().column_headers(BOTH, n=Counted())
    assert numbers(report) == [["Placebo\nN=3", "Drug\nN=4"]]
    empty = pd.DataFrame({"stat": [], "p": [], "d": []})
    report = tr.Report(empty, row_labels="stat").column_headers(BOTH, n=Counted())
    assert numbers(report) == [["Placebo\nN=3", "Drug\nN=4"]]


# ---- steps after n= ----------------------------------------------------------

SEXES = {
    ("F", "Placebo"): 2,
    ("F", "Drug"): 1,
    ("M", "Placebo"): 1,
    ("M", "Drug"): 3,
}


def test_a_new_name_keeps_the_number():
    report = paged("SEX").column_headers(BOTH, n=SEXES)
    want = [["PBO\nN=2", "Drug\nN=1"], ["PBO\nN=1", "Drug\nN=3"]]
    report = report.column_headers({"p": "PBO"})
    assert numbers(report) == want
    assert numbers(report.replace_text({"F": "Women"})) == want
    asked = paged("SEX").column_headers(BOTH, n=Counted())
    asked = asked.column_headers({"p": "PBO"}).replace_text({"F": "Women"})
    assert numbers(asked) == want


def test_a_new_name_keeps_the_number_over_several_columns():
    report = severity(n={"Placebo": 86, "Drug": 96})
    with pytest.raises(tr.ReportError, match=r"'Placebo' prints in a header\."):
        numbers(report.replace_text({"Placebo": "PBO"}))
    both = {"New arm": {"d1": "Mild", "d2": "Severe"}}
    report = severity(n={"Placebo": 86, "Drug": 96}).column_headers(both)
    assert numbers(report)[0][:2] == ["Placebo\nN=86", "New arm\nN=96"]


def test_each_new_name_has_the_number_of_its_own_old_name():
    # Below another label, and written without it in the key.
    data = pd.DataFrame({"term": ["Rash"], "a": ["1"], "b": ["2"]})
    doses = {"Drug": {"a": "Low", "b": "High"}}
    report = tr.Report(data, row_labels="term")
    report = report.column_headers(doses, n={"Low": 50, "High": 46})
    report = report.column_headers({"a": "5 mg", "b": "10 mg"})
    assert numbers(report)[0][-2:] == ["5 mg\nN=50", "10 mg\nN=46"]


def test_the_label_of_the_data_is_an_old_name_too():
    data = pd.DataFrame({"stat": ["n"], "p": ["3"], "d": ["4"]})
    data.attrs["labels"] = BOTH
    report = tr.Report(data, row_labels="stat")
    report = report.column_headers(n={"Placebo": 86, "Drug": 96})
    report = report.column_headers({"p": "PBO", "d": "Drug"})
    assert numbers(report) == [["PBO\nN=86", "Drug\nN=96"]]


def test_a_label_has_the_number_of_the_name_that_it_shows():
    report = flat().column_headers(BOTH, n={"Placebo": 86, "Drug": 96})
    changed = report.column_headers({"p": "Drug", "d": "Placebo"})
    assert numbers(changed) == [["Drug\nN=96", "Placebo\nN=86"]]
    # Its number belongs to the other column now, so this one has none.
    with pytest.raises(tr.ReportError, match="no number for 'Other'"):
        pages(report.column_headers({"p": "Other", "d": "Placebo"}))


def test_a_column_or_a_page_that_is_hidden_needs_no_number():
    report = paged("SEX").column_headers(BOTH, n=SEXES)
    assert numbers(report.cells(columns="Drug", visible=False)) == [
        ["Placebo\nN=2"],
        ["Placebo\nN=1"],
    ]
    assert numbers(report.cells(rows={"SEX": "M"}, visible=False)) == [
        ["Placebo\nN=2", "Drug\nN=1"]
    ]
    some = severity(n={"Placebo": 86, "Drug": 96})
    assert numbers(some.cells(columns="Drug", visible=False))[0][:1] == [
        "Placebo\nN=86"
    ]
    # A number that no label has is still an error.
    wrong = paged("SEX").column_headers(BOTH, n={**SEXES, ("X", "Drug"): 1})
    with pytest.raises(tr.ReportError, match=r"\('X', 'Drug'\)"):
        pages(wrong.cells(columns="Drug", visible=False))


def test_what_is_hidden_can_have_a_new_name():
    report = paged("SEX").column_headers(BOTH, n=SEXES).replace_text({"M": "Men"})
    men = report.cells(rows={"SEX": "M"}, visible=False)
    assert numbers(men) == [["Placebo\nN=2", "Drug\nN=1"]]
    unknown = {("Missing", "Placebo"): 5, ("Missing", "Drug"): 6}
    report = paged("SEX", rows=(("F",), ("M",), (None,)))
    report = report.column_headers(BOTH, n={**SEXES, **unknown})
    assert len(numbers(report)) == 3
    assert len(numbers(report.cells(rows={"SEX": None}, visible=False))) == 2
    data = pd.DataFrame({"term": ["Rash"], "a": ["1"], "b": ["2"]})
    report = tr.Report(data, row_labels="term")
    doses = {"Drug": {"a": "Low", "b": "High"}}
    report = report.column_headers(doses, n={"Low": 50, "High": 46})
    assert numbers(report.cells(columns="Low", visible=False)) == [
        ["Drug", "High\nN=46"]
    ]


def test_a_wrong_name_is_an_error_beside_a_hidden_column_too():
    report = flat().column_headers(BOTH, n={"Placebo": 86, "Drug": 96, "Drugg": 1})
    with pytest.raises(tr.ReportError, match="'Drugg'"):
        pages(report.cells(columns="Drug", visible=False))


# ---- the treatment on the pages


class Trial:
    """Subject data: they count a treatment, and nothing else."""

    def __counts__(self, columns):
        known = {"Placebo": 86, "Drug": 96}
        return known[columns.get("by", columns["arm"])]


def of_grades(**words):
    data = pd.DataFrame(
        {
            "arm": ["Drug", "Placebo"],
            "term": ["Rash", "Rash"],
            "one": ["7", "2"],
            "two": ["1", "0"],
        }
    )
    return tr.Report(data, row_labels="term", pages="arm").column_headers(
        {"one": "Grade 1", "two": "Grade 2"}, **words
    )


def labels_of(report):
    return [x.strip() for x in str(report).splitlines() if "N=" in x or "arm:" in x]


SIZES = pd.Series([96, 86], pd.Index(["Drug", "Placebo"], name="arm"))


@pytest.mark.parametrize("n", [Trial(), {"Placebo": 86, "Drug": 96}, SIZES])
def test_n_of_a_page_stands_behind_its_label(n):
    assert labels_of(of_grades(n=n)) == ["arm: Drug (N=96)", "arm: Placebo (N=86)"]


def test_n_of_a_page_stands_alone_if_the_title_names_the_page():
    report = of_grades(n=Trial()).title("Events, {arm}")
    assert labels_of(report) == ["N=96", "N=86"]


def test_n_of_a_page_can_be_hidden_and_has_a_text_of_its_own():
    report = of_grades(n=Trial())
    assert labels_of(report.column_headers(n=False)) == ["arm: Drug", "arm: Placebo"]
    text = report.column_headers(n_text="{n} subjects")
    assert labels_of(text) == ["arm: Drug (96 subjects)", "arm: Placebo (86 subjects)"]


def test_a_text_for_n_in_a_list_without_any_n_warns_once():
    plain = tr.Report(pd.DataFrame({"a": ["x"], "b": [1]}))
    both = tr.Report([plain, plain]).column_headers(n_text="{n} subjects")
    with pytest.warns(tr.ReportWarning, match="nothing says N") as said:
        str(both)
    assert len(said) == 1


def test_a_text_for_n_in_a_list_is_for_the_tables_that_have_n():
    plain = tr.Report(pd.DataFrame({"a": ["x"], "b": [1]}))
    both = tr.Report([plain, of_grades(n=Trial())])
    assert "96 subjects" in str(both.column_headers(n_text="{n} subjects"))


def test_a_page_without_its_number_stops():
    with pytest.raises(tr.ReportError, match="no number for the page 'Placebo'"):
        str(of_grades(n={"Drug": 96}))
    with pytest.raises(tr.ReportError, match="'Placbo', and there is no such page"):
        str(of_grades(n={"Drug": 96, "Placebo": 86, "Placbo": 86}))


def test_two_page_columns_and_all():
    data = pd.DataFrame(
        {"arm": ["Drug", "Drug"], "sex": ["F", "M"], "term": "Rash", "one": ["7", "2"]}
    )
    report = tr.Report(data, row_labels="term", pages=["arm", "sex"])
    own = report.column_headers(n={("Drug", "F"): 40, ("Drug", "all"): 96})
    assert labels_of(own) == ["arm: Drug, sex: F (N=40)", "arm: Drug, sex: M (N=96)"]


@pytest.mark.parametrize("grades", [["Low", "High"], ["Low", "High", "N"]])
def test_a_page_and_a_label_can_have_the_same_name(grades):
    cells = {name: ["1", "2"] for name in grades}
    data = pd.DataFrame({"arm": ["High", "Low"], "term": ["Rash"] * 2, **cells})
    report = tr.Report(data, row_labels="term", pages="arm")
    counted = report.column_headers(n={"High": 86, "Low": 72})
    assert labels_of(counted) == ["arm: High (N=86)", "arm: Low (N=72)"]


def test_a_number_for_all_pages_is_printed_on_an_empty_table_too():
    empty = pd.DataFrame({"visit": [], "stat": [], "p": [], "d": []})
    report = tr.Report(empty, row_labels="stat", pages="visit")
    every = report.column_headers(BOTH, n={("all", "Placebo"): 86, ("all", "Drug"): 9})
    assert column_headers(every) == [["", "Placebo\nN=86", "Drug\nN=9"]]
    # Nobody knows which visit an empty table is for.
    one = report.column_headers(BOTH, n={("Week 8", "Placebo"): 86, ("all", "Drug"): 9})
    assert column_headers(one) == [["", "Placebo", "Drug"]]


def test_a_number_for_a_label_that_two_columns_have_stops():
    data = pd.DataFrame({"stat": ["n"], "p": ["1"], "d": ["2"]})
    data.attrs["labels"] = {"p": "Mild", "d": "Mild"}  # the data itself says so
    report = tr.Report(data, row_labels="stat")
    with pytest.raises(tr.ReportError, match=r"2 columns are .* n=\{\"p\": "):
        column_headers(report.column_headers(n={"Mild": 5}))
    named = report.column_headers(n={"p": 5, "d": 6})
    assert column_headers(named) == [["", "Mild\nN=5", "Mild\nN=6"]]
    one = report.column_headers(columns="d", n={"Mild": 6})
    assert column_headers(one) == [["", "Mild", "Mild\nN=6"]]


# ---- n_text= for some labels, and in Markdown -----------------------------

SIZED = {"Placebo": 86, "Drug": 96}


def sized(**words):
    return flat().column_headers(BOTH, n=SIZED, **words)


def test_a_text_for_n_can_be_for_some_labels():
    want = [["Placebo\nN=86", "Drug\nall 96"]]
    assert numbers(sized().column_headers(columns="Drug", n_text="all {n}")) == want
    # The numbers can come later, and the last text wins.
    later = flat().column_headers(BOTH).column_headers(columns="d", n_text="all {n}")
    assert numbers(later.column_headers(n=SIZED)) == want
    both = later.column_headers(n=SIZED, n_text="N={n}")
    assert numbers(both) == [["Placebo\nN=86", "Drug\nN=96"]]
    # A label over columns is one of them.
    report = severity().column_headers(MILD, n=SIZED)
    report = report.column_headers(columns="Drug", n_text="all {n}")
    assert column_headers(report)[0][1:] == ["Placebo\nN=86", "Drug\nall 96"]


def test_a_text_for_n_prints_numbers_again():
    report = sized().column_headers(n=False)
    assert numbers(report.column_headers(columns="Drug", n_text="N={n}")) == [
        ["Placebo", "Drug\nN=96"]
    ]
    of_page = of_grades(n=Trial()).column_headers(n=False)
    assert labels_of(of_page.column_headers(n_text="N={n}")) == [
        "arm: Drug (N=96)",
        "arm: Placebo (N=86)",
    ]


def italic(report):
    """The words in italics above the columns, and all words there."""
    row = pages(report)[0].header[-1]
    text = [piece for cell in row.cells[1:] for piece in cell.text]
    leaning = [piece.text for piece in text if piece.look and piece.look.italic]
    return leaning, [cell.plain for cell in row.cells[1:]]


def test_a_text_for_n_can_be_in_markdown():
    words = tr.markdown("*N* = {n}")
    want = ["N", "N"], ["Placebo\nN = 86", "Drug\nN = 96"]
    assert italic(sized(n_text=words)) == want
    assert italic(sized().theme(tr.Theme().column_headers(n_text=words))) == want
    # The name of the column is no Markdown, and stays as it was written.
    stars = sized(n_text=words).column_headers({"p": "A*B* [x] <i> 1. #"})
    assert italic(stars)[1][0] == "A*B* [x] <i> 1. #\nN = 86"
    assert italic(stars)[0] == ["N", "N"]
    page = of_grades(n=Trial()).column_headers(n_text=words)
    assert labels(page) == ["arm: Drug (N = 96)", "arm: Placebo (N = 86)"]


@pytest.mark.parametrize(
    ("kind", "want"),
    [
        ("html", '<span style="font-style:italic">N</span> = 86'),
        ("rtf", r"{\i N} = 86"),
        ("tex", r"\textit{N} = 86"),
        ("docx", "<w:i/>"),
    ],
)
def test_n_in_italics_in_a_file(made, kind, want):
    raw = made(sized(n_text=tr.markdown("*N* = {n}")), kind)
    if kind == "docx":
        said = docx_parts(raw)["word/document.xml"]
        runs = re.findall(r"<w:r>.*?</w:r>", said, re.S)
        assert [want in run for run in runs if ">N<" in run] == [True, True]
        assert not any(want in run for run in runs if "= 86" in run)
    else:
        assert want in raw.decode("utf-8")


def test_n_in_italics_in_a_pdf(made):
    raw = made(sized(n_text=tr.markdown("*N* = {n}")), "pdf")
    letters = pdfplumber.open(io.BytesIO(raw)).pages[0].chars
    fonts = {one["fontname"] for one in letters if one["text"] == "N"}
    assert len(fonts) == 1 and re.search("Italic|Oblique", fonts.pop())
    others = {one["fontname"] for one in letters if one["text"] in "=86"}
    assert not any(re.search("Italic|Oblique", one) for one in others)


# ---- {n} in the text of a label -------------------------------------------

INSIDE = {"p": "Placebo (N={n})", "d": "Drug"}


def test_n_stands_in_the_label_itself():
    want = [["Placebo (N=86)", "Drug\nN=96"]]
    for n in (SIZED, {"p": 86, "Drug": 96}, {"Placebo (N={n})": 86, "d": 96}):
        assert numbers(flat().column_headers(INSIDE, n=n)) == want
    assert numbers(sized().column_headers({"p": "Placebo (N={n})"})) == want
    assert numbers(flat().column_headers(INSIDE, n=Counted())) == [
        ["Placebo (N=3)", "Drug\nN=4"]
    ]
    # A number for each page.
    report = paged("SEX").column_headers(INSIDE, n=Counted())
    assert numbers(report) == [
        ["Placebo (N=2)", "Drug\nN=1"],
        ["Placebo (N=1)", "Drug\nN=3"],
    ]


def test_a_line_below_n_stays_below_a_label_with_n():
    report = flat().column_headers(INSIDE, n=SIZED, n_text="N={n}\nn (%)")
    assert numbers(report) == [["Placebo (N=86)\nn (%)", "Drug\nN=96\nn (%)"]]


def test_n_in_labels_above_labels():
    over = {"Drug (N={n})": MILD["Drug"], "Placebo": MILD["Placebo"]}
    report = severity().column_headers(over, n=SIZED)
    assert column_headers(report)[0][1:] == ["Placebo\nN=86", "Drug (N=96)"]
    # Both the upper and the lower label can have a number.
    low = {"Drug": {"d1": "Mild ({n} subjects)", "d2": "Severe"}}
    n = {"Drug": 96, "Mild": 21}
    report = tr.Report(pd.DataFrame({"term": ["Rash"], "d1": ["3"], "d2": ["4"]}))
    report = report.column_headers({"term": "", **low}, n=n)
    assert column_headers(report) == [
        ["", "Drug\nN=96"],
        ["", "Mild (21 subjects)", "Severe"],
    ]


def test_a_label_with_n_has_its_name_in_every_step():
    report = flat().column_headers(INSIDE, n=SIZED)
    assert numbers(report.cells(columns="Placebo", visible=False)) == [["Drug\nN=96"]]
    renamed = report.column_headers({"p": "Control, N={n}"})
    assert numbers(renamed) == [["Control, N=86", "Drug\nN=96"]]


def test_n_in_a_label_in_markdown_and_as_it_is():
    bold = {"p": tr.markdown("Placebo (*N* = {n})"), "d": "{{n}}"}
    report = flat().column_headers(bold, n={"Placebo": 86, "d": 96})
    assert italic(report) == (["N"], ["Placebo (N\u00a0=\u00a086)", "{n}\nN=96"])


@pytest.mark.parametrize(
    "report",
    [
        flat().column_headers(INSIDE),
        flat().column_headers(INSIDE, n=SIZED).column_headers(n=False),
        flat().column_headers(INSIDE).column_headers({"d": "Drug"}, n={"Drug": 96}),
        of_grades(n=Trial()).column_headers({"one": "Placebo (N={n})"}),
    ],
)
def test_a_label_with_n_and_no_number_stops(report):
    right = r"'Placebo \(N=\{n\}\)' needs a number for \{n\}.*n=\{\"Placebo\": 86\}"
    with pytest.raises(tr.ReportError, match=right):
        pages(report)
    assert pages(report.column_headers(visible=False))


def test_the_name_of_a_page_column_has_no_place_for_n():
    with pytest.raises(tr.ReportError, match=r"'Arm \{n\}' needs a number"):
        pages(of_grades(n=Trial()).column_headers({"arm": "Arm {n}"}))


def test_a_page_without_data_prints_the_name_without_n():
    report = paged("SEX", rows=()).column_headers(INSIDE, n={("F", "Placebo"): 3})
    assert numbers(report)[0] == ["Placebo", "Drug"]


def test_the_values_of_pages_with_n_in_the_label():
    frame = paged("SEX").column_headers(INSIDE, n=Counted()).frame
    assert list(frame)[1:] == ["Placebo", "Drug"]
    assert [one for one in frame["Placebo"] if "N=" in one] == [
        "Placebo (N=2)",
        "Placebo (N=1)",
    ]


def test_a_page_for_each_test_says_how_to_write_the_same_n_on_all_pages():
    data = pd.DataFrame({"test": ["ALT", "AST"], "Placebo": [1, 2], "Drug": [3, 4]})
    report = tr.Report(data, pages="test")
    with pytest.raises(tr.ReportError, match=r"n=\{\('all', 'Placebo'\): 3, \.\.\.\}"):
        pages(report.column_headers(n=Counted()))
    same = report.column_headers(n={("all", "Placebo"): 3, ("all", "Drug"): 4})
    assert column_headers(same)[0][-2:] == ["Placebo\nN=3", "Drug\nN=4"]


def test_a_whole_header_that_was_typed_has_no_line_twice():
    """As the FDA guide prints it: name, dose, N, ``n (%)``."""
    typed = {**INSIDE, "p": "Placebo\n0 mg\nN={n}\nn (%)"}
    report = flat().column_headers(typed, n={"p": 86, "d": 96}, n_text="N={n}\nn (%)")
    assert numbers(report) == [["Placebo\n0 mg\nN=86\nn (%)", "Drug\nN=96\nn (%)"]]
