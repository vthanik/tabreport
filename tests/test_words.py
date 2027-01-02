"""The words of the steps: what they do on plain data, and the help for wrong ones."""

import io
import re
import warnings
from pathlib import Path

import pandas as pd
import pytest
from seen import Told, column_headers, looks, notes, pages, texts, titles

import tabreport as tr

LAB = pd.DataFrame(
    {
        "PARAM": ["ALT", "ALT", "AST", "AST"],
        "stat": ["Mean", "SD", "Mean", "SD"],
        "drug": [0.125, 2.5, 160.0, None],
        "placebo": [-0.04, 1.005, 159.95, 3.0],
    }
)


def lab():
    return tr.Report(
        LAB, row_labels="stat", columns=["drug", "placebo"]
    ).column_headers({"drug": "Drug", "placebo": "Placebo"})


def values(report):
    return [row[1:] for row in texts(report)]


# ---- precision() -------------------------------------------------------------


def test_halves_are_rounded_away_from_zero():
    # By hand: 0.125 to 0.13, 2.5 to 3 (Python alone gives 0.12 and 2).
    assert values(lab().precision(".2f", columns="drug"))[0][0] == "0.13"
    assert values(lab().precision(".0f"))[1] == ["3", "1"]
    assert values(lab().precision(".2f"))[1] == ["2.50", "1.01"]


def test_a_small_number_below_zero_has_no_sign_when_it_prints_as_zero():
    assert values(lab().precision(".1f"))[0][1] == "0.0"
    assert values(lab().precision(".2f"))[0][1] == "-0.04"


def test_each_parameter_has_its_own_decimals():
    report = (
        lab()
        .precision(".2f", rows={"PARAM": "ALT"})
        .precision(".0f", rows={"PARAM": "AST"})
    )
    assert values(report) == [
        ["0.13", "-0.04"],
        ["2.50", "1.01"],
        ["160", "160"],
        ["", "3"],
    ]


def test_a_function_is_a_format():
    report = lab().precision(lambda value: f"<{value:g}>", columns="drug")
    assert [row[0] for row in values(report)] == ["<0.125>", "<2.5>", "<160>", ""]


def test_text_has_no_decimals():
    data = pd.DataFrame({"row": ["a"], "x": ["1.25"]})
    with pytest.raises(tr.ReportError, match="'x' holds text and no numbers"):
        texts(tr.Report(data).precision(".1f", columns="x"))
    with pytest.raises(tr.ReportError, match="finished text"):
        texts(tr.Report(data).precision(".1f"))


# ---- cells() on plain data ---------------------------------------------------


def test_a_plain_number_is_compared_itself():
    # 159.95 prints as 160.0, but it is below 160.
    report = lab().precision(".1f").cells(when=">=160", bold=True)
    assert looks(report, "bold")[2] == [None, True, None]
    assert not any(any(row) for i, row in enumerate(looks(report, "bold")) if i != 2)


def test_missing_cells_get_a_text():
    report = lab().cells(when="missing", text="NE")
    assert values(report)[3] == ["NE", "3"]
    assert sum(cell == "NE" for row in values(report) for cell in row) == 1


def test_rows_and_columns_can_be_hidden():
    data = pd.DataFrame(
        {"RACE": ["White", None, "Asian"], "a": [1, 2, 3], "b": [4, 5, 6]}
    )
    report = tr.Report(data, row_labels="RACE")
    assert texts(report.cells(rows={"RACE": None}, visible=False)) == [
        ["White", "1", "4"],
        ["Asian", "3", "6"],
    ]
    assert values(report.cells(columns="a", visible=False)) == [["4"], ["5"], ["6"]]
    one = report.cells(rows="Asian", columns="a", visible=False)
    assert texts(one)[2] == ["Asian", "", "6"]
    with pytest.raises(tr.ReportError, match="would hide the whole table"):
        texts(report.cells(visible=False))


# ---- a step that is written twice --------------------------------------------


def test_a_second_call_changes_only_what_it_names():
    report = lab().cells(rows="Mean", bold=True).cells(rows="Mean", color="navy")
    assert looks(report, "bold")[0][1] is True
    assert looks(report, "color")[0][1] is not None
    assert looks(report, "bold")[1][1] is None
    paper = lab().page(orientation="portrait").page(fontsize=7)
    page = next(iter(paper._ready())).pages()[0].page
    assert (page.font_size, page.orientation) == (7, "portrait")


def test_a_title_is_replaced_and_a_footnote_is_added():
    report = lab().title("One").title("Two").add_footnote("A.").add_footnote("B.")
    assert (titles(report), notes(report)) == (["Two"], ["A.", "B."])


def test_a_list_that_changes_later_changes_no_report():
    lines, heads = ["Table 1"], {"drug": "Drug"}
    report = tr.Report(LAB, row_labels="stat", columns=["drug"]).column_headers(heads)
    asked = report.cells(rows=lines_of(LAB)).title(*lines)
    lines.append("More")
    heads["placebo"] = "Placebo"
    assert titles(asked) == ["Table 1"]
    assert values(report)[0] == ["0.125"]


def lines_of(data):
    return list(data["stat"].unique())


# ---- the help for a wrong name -----------------------------------------------


@pytest.mark.parametrize(
    ("name", "right"),
    [
        ("footnote", ".add_footnote("),
        ("style", ".cells("),
        ("format", ".precision("),
        ("show_n", ".column_headers("),
        ("spanners", '{"Drug": {"drug_mild": "Mild"}}'),
        ("split_by", 'tr.Report(data, pages="SEX")'),
        ("groups", 'tr.Report(data, row_groups="VISIT")'),
        ("font", 'tr.Theme().font("Arial")'),
        ("to_docx", ".save("),
        ("add_p", "a report calculates nothing"),
        ("titel", "'title'"),
    ],
)
def test_a_step_that_does_not_exist_shows_the_right_line(name, right):
    with pytest.raises(tr.ReportError) as error:
        getattr(lab(), name)
    assert str(error.value).startswith(f"There is no step .{name}()")
    assert right in str(error.value)
    # Python itself asks for attributes too, and must hear a plain no.
    assert not hasattr(lab(), name)


@pytest.mark.parametrize(
    ("call", "right"),
    [
        (lambda: lab().cells(font_size=8), "cells(): there is no font_size=, write "),
        (lambda: lab().cells(colour="red"), "write color="),
        (lambda: lab().cells(rows="Mean", hide=True), "write visible=False"),
        (lambda: lab().page(font="Arial"), 'tr.Theme().font("Arial")'),
        (lambda: lab().page(orientaton="portrait"), "'orientation'"),
        (lambda: tr.Report(LAB, columns=["drugs"]), "'drug'"),
        (lambda: tr.Report(LAB, split_by="PARAM"), "write pages="),
        (lambda: tr.Report(LAB, groups="PARAM"), "write row_groups="),
        (lambda: lab().cells(), "cells() says nothing"),
        (
            lambda: lab().cells("Mean"),
            "write the name of the parameter in front of the value, such as .cells(",
        ),
        (lambda: lab().page(orientation="tall"), "one of 'landscape', 'portrait'"),
        (lambda: lab().cells(bold="yes"), "True or False"),
        (lambda: lab().page(fontsize=0), "above 0"),
        (lambda: texts(lab().page(width="300%")), "more than the whole width"),
        (lambda: texts(lab().page(width="100.5%")), "more than the whole width"),
        (lambda: texts(lab().page(width=12)), "more than the 9.00 in between"),
        (lambda: lab().cells(columns="n", width="300%"), "more than the whole width"),
        (lambda: lab().cells(rows=lambda d: d), '{"SEX": "F"}'),
    ],
)
def test_a_wrong_word_shows_the_right_one(call, right):
    with pytest.raises(tr.ReportError) as error:
        call()
    assert right in str(error.value)


@pytest.mark.parametrize(
    ("large", "small"),
    [
        (lambda: lab().page(size="A4"), lambda: lab().page(size="a4")),
        (
            lambda: lab().page(orientation="Portrait", align="Right", width="50%"),
            lambda: lab().page(orientation="portrait", align="right", width="50%"),
        ),
        (lambda: lab().theme("Journal"), lambda: lab().theme("journal")),
        (
            lambda: lab().theme(tr.Theme("Journal")),
            lambda: lab().theme(tr.Theme("journal")),
        ),
        (
            lambda: lab().cells(columns="drug", align="Decimal"),
            lambda: lab().cells(columns="drug", align="decimal"),
        ),
        (
            lambda: lab().cells(when="Missing", text="NE"),
            lambda: lab().cells(when="missing", text="NE"),
        ),
        (
            lambda: lab().borders("Below Column Headers", linestyle="Double"),
            lambda: lab().borders("below column headers", linestyle="double"),
        ),
        (
            lambda: lab().borders("Below", rows="Mean"),
            lambda: lab().borders("below", rows="Mean"),
        ),
    ],
)
def test_capitals_do_not_count_where_few_words_are_allowed(large, small):
    assert large()._repr_html_() == small()._repr_html_()
    assert pdf_of(large()) == pdf_of(small())


def pdf_of(report):
    file = io.BytesIO()
    report.save(file, format="PDF")
    # A file says when it was made.
    return re.sub(rb"D:\d{14}|/ID ?\[.*?\]", b"", file.getvalue())


def test_a_picture_has_its_place_in_capitals_too():
    picture = (Path(__file__).parent / "figures/high.jpg").read_bytes()
    assert (
        tr.Report(picture, align="Left")._repr_html_()
        == tr.Report(picture, align="left")._repr_html_()
    )


@pytest.mark.parametrize(
    ("call", "right"),
    [
        (lambda: lab().cells(rows="Meen", bold=True), "'Mean'"),
        (lambda: lab().cells(columns="Drugs", bold=True), "'Drug'"),
        (lambda: lab().cells(rows={"PARAM": "ALP"}, bold=True), "'ALT'"),
        (lambda: lab().cells(rows={"PARM": "ALT"}, bold=True), "'PARAM'"),
        (lambda: lab().column_headers({"drugs": "Drug"}), "'drug'"),
        (lambda: tr.Report(LAB, row_labels="stats"), "'stat'"),
    ],
)
def test_a_wrong_row_or_column_shows_the_one_that_is_meant(call, right):
    with pytest.raises(tr.ReportError, match="Did you mean") as error:
        texts(call())
    assert right in str(error.value)


# ---- names of the package, and words that change nothing -----------------------


@pytest.mark.parametrize(
    ("name", "right"),
    [
        ("save", ".save("),
        ("figure", "tr.Report(plot)"),
        ("journal", '.theme("journal")'),
        ("raport", "Did you mean 'Report'?"),
        ("one_pages", "'one_page'"),
    ],
)
def test_a_name_that_the_package_does_not_have_shows_the_right_line(name, right):
    with pytest.raises(tr.ReportError) as error:
        getattr(tr, name)
    assert str(error.value).startswith(f"There is no tr.{name}. ")
    assert right in str(error.value)
    assert not hasattr(tr, name) and not hasattr(tr, "__wrapped__")


def test_a_text_for_n_without_n_says_that_it_changes_nothing():
    report = lab().column_headers(n_text="{n} subjects")
    with pytest.warns(tr.ReportWarning, match=r"n_text=.*nothing says N"):
        texts(report)
    # In a theme or for a list it is for the tables that have an N.
    texts(lab().theme(tr.Theme().column_headers(n_text="{n} subjects")))
    counted = lab().column_headers(n={"Drug": 5, "Placebo": 6})
    both = tr.Report([lab(), counted]).column_headers(n_text="{n} subjects")
    drug = [table.header[0].cells[1].plain for table in pages(both)]
    assert drug == ["Drug", "Drug\n5 subjects"]


def test_a_title_stops_at_a_name_that_is_no_page_column():
    with pytest.raises(tr.ReportError, match=r"\{PARAMS\}.*Known are \{PARAM\}"):
        tr.Report(LAB, pages="PARAM").title("Table 1", "{PARAMS}")
    with pytest.raises(tr.ReportError, match=r"\{PARAM\}.*write it twice"):
        lab().title("{PARAM}")
    for list_ in ([tr.Report(LAB, pages="PARAM")], [tr.Report(LAB, pages="stat")]):
        tr.Report(list_).title("{PARAM}")  # Each table of a list has its own pages.


@pytest.mark.parametrize(
    ("words", "right"),
    [
        ({"indent": "level"}, "indent= is for a data frame, and this is a list"),
        ({"pages": "SEX"}, "pages= is for a data frame, and this is a list"),
        ({"width": 3}, "width= is for a picture, and this is a list"),
    ],
)
def test_an_argument_says_what_it_is_for(words, right):
    with pytest.raises(tr.ReportError, match=right):
        tr.Report([lab()], **words)


def test_the_warning_about_the_width_names_the_width_that_was_written():
    with pytest.warns(tr.ReportWarning) as seen:
        texts(lab().page(width="10mm"))
    said = str(seen[0].message)
    assert "width= gives 0.39 in" in said and "the page has" not in said


def test_a_warning_comes_once_for_all_files(tmp_path):
    files = [tmp_path / f"t.{kind}" for kind in ("pdf", "docx", "rtf", "xlsx")]
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        lab().page(width="10mm").save(*files)
        lab().page(width="10mm").save(files[0])
    assert len(seen) == 2 and {one.filename for one in seen} == {__file__}


# ---- one word: label ----------------------------------------------------------


@pytest.mark.parametrize(
    ("write", "message"),
    [
        (lambda r: r.column_headings({"n": "N"}), r"word here is \.column_headers\(\)"),
        (lambda r: r.section_headings("column"), r"word here is \.row_groups\(\)"),
        (lambda r: r.stub(), r"word here is \.row_labels\(\)"),
        (lambda r: r.cols_label(n="N"), r"word here is \.column_headers\(\)"),
        (lambda r: r.tab_stubhead("A"), r"word here is \.row_labels\(header="),
        (lambda r: r.tab_spanner("A"), r"column_headers\(\{"),
        (
            lambda r: r.level_labels(own_column=True),
            r'table is made: layout="tabular"',
        ),
        (lambda r: r.row_labels(heading="Age"), r"\.row_labels\(header="),
        (lambda r: r.row_labels(label="Age"), r"\.row_labels\(header="),
        (lambda r: r.row_groups(place="column"), 'write layout="tabular"'),
        (lambda r: r.row_groups(own_column=True), 'write layout="tabular"'),
        (lambda r: r.row_groups(repeat=1), "repeat= must be True or False"),
        (lambda r: r.row_labels({"F": "Women"}), r"\.replace_text\("),
        (lambda r: r.column_headers(row_labels="A"), r"\.row_labels\(header="),
        (lambda r: r.column_headers(headings={"n": "N"}), "write headers="),
        (lambda r: r.row_labels(header=1), "header= takes text"),
        (lambda r: r.no_data(column_headings=False), "word here is column_headers="),
        (lambda r: r.borders("below headings"), "called 'below column headers' here"),
        (lambda r: tr.Theme().row_labels(header="A"), "belong to one table"),
        (lambda r: tr.Theme().row_groups("A", bold=True), "belong to one table"),
    ],
)
def test_the_old_words_show_the_new_ones(write, message):
    with pytest.raises(tr.ReportError, match=message):
        write(lab())


def test_an_object_with_an_old_word_gets_the_new_one():
    told = Told(pd.DataFrame(LAB), steps=[("column_headings", [], {"n_text": "{n}"})])
    with pytest.raises(tr.ReportError, match=r"The word here is \.column_headers\(\)"):
        tr.Report(told)


def test_the_label_above_the_row_labels():
    data = pd.DataFrame({"row_labels": ["a"], "p": ["1"]})
    report = tr.Report(data, row_labels="row_labels")
    assert column_headers(report.row_labels(header="Event")) == [["Event", "p"]]
    # A column that is called so is named in the dictionary, as any other column.
    named = report.column_headers({"p": "Placebo", "row_labels": "Term"})
    assert column_headers(named) == [["Term", "Placebo"]]
    # It names no column, so all columns are printed, and {n} still reaches them.
    counted = report.column_headers(n={"p": 5}).row_labels(header="Event")
    assert column_headers(counted) == [["Event", "p\n(N=5)"]]
    # A list hands it down to a table with labels of its own.
    listed = tr.Report([report.column_headers({"p": "Placebo"})])
    listed = listed.column_headers({"p": "P"}).row_labels(header="Event")
    assert column_headers(listed) == [["Event", "Placebo"]]
