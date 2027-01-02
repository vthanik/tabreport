"""The way to ``great_tables``, and what is lost on it."""

import re
import warnings
import zipfile

import pandas as pd
import polars as pl
import pytest
from great_tables import GT
from seen import Told

import tabreport as tr
from tabreport._html import read

DATA = pd.DataFrame(
    {
        "sex": ["F", "F", "M"],
        "soc": ["Skin", "Skin", "Skin"],
        "term": ["Any", "Rash", "Any"],
        "level": [0, 1, 0],
        "p": ["7 (13.2)", "7 (13.2)", "0"],
        "d": ["9 (16.4)", "2 (3.6)", "1 (2.4)"],
    }
)


def report(**words):
    data = DATA[["term", "p", "d", *words.values()]]
    return tr.Report(data, row_labels="term", **words)


def rows(table):
    """What a browser shows of the table, row by row."""
    root = read(table.as_raw_html())
    lines = [node for node in root.walk() if node.tag == "tr"]
    found = [[c.text().strip() for c in line.elements("td", "th")] for line in lines]
    return [[" ".join(text.split()) for text in line] for line in found if any(line)]


def test_everything_that_has_a_place_is_there():
    one = report(row_groups="soc").title("Table 1", "Events").add_footnote("Safety.")
    one = one.row_labels(header="Preferred term")
    one = one.column_headers({"Study drug": {"p": "Placebo", "d": "Drug"}})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        table = one.to_gt()
    assert isinstance(table, GT)
    assert rows(table) == [
        ["Table 1"],
        ["Events"],
        ["Preferred term", "Study drug"],
        ["Placebo", "Drug"],
        ["Skin"],
        ["Any", "7 (13.2)", "9 (16.4)"],
        ["Rash", "7 (13.2)", "2 (3.6)"],
        ["Any", "0", "1 (2.4)"],
        ["Safety."],
    ]


def test_looks_indents_and_numbers_of_subjects():
    one = report(indent="level").cells(rows="Any", columns="p", background="#FFEE00")
    one = one.column_headers({"p": "Placebo", "d": "Drug"}, n={"p": 86, "d": 96})
    table = one.to_gt()
    assert rows(table)[0] == ["", "Placebo N=86", "Drug N=96"]
    cells = [n for n in read(table.as_raw_html()).walk() if n.tag in ("td", "th")]
    yellow = [n.text() for n in cells if "#FFEE00" in n.get("style")]
    assert yellow == ["7 (13.2)", "0"]
    indented = [n.text() for n in cells if "gt_indent_1" in n.get("class")]
    assert indented == ["Rash"]


def test_pages_become_groups():
    one = report(pages="sex").column_headers({"sex": "Sex", "p": "P", "d": "D"})
    assert rows(one.to_gt()) == [
        ["", "P", "D"],
        ["Sex: F"],
        ["Any", "7 (13.2)", "9 (16.4)"],
        ["Rash", "7 (13.2)", "2 (3.6)"],
        ["Sex: M"],
        ["Any", "0", "1 (2.4)"],
    ]


@pytest.mark.parametrize(
    ("change", "lost"),
    [
        (lambda r: r.page_header(left="Study 1"), "page header and footer"),
        (lambda r: r.page_footer(left="Study 1"), "page header and footer"),
        (lambda r: r.page_breaks(keep_together="term"), "page breaks"),
        (lambda r: r.page_breaks(column_groups=[["p"], ["d"]]), "page breaks"),
        (lambda r: r.page(size="a4"), "paper and size of the text"),
        (lambda r: r.borders("all"), r"lines of borders\(\)"),
    ],
)
def test_a_warning_says_what_is_lost(change, lost):
    with pytest.warns(tr.ReportWarning, match=f"no place for: {lost}\\.$"):
        table = change(report()).to_gt()
    assert rows(table)[1] == ["Any", "7 (13.2)", "9 (16.4)"]


def test_numbers_that_differ_between_the_pages_are_lost():
    n = {("F", "p"): 53, ("F", "d"): 55, ("M", "p"): 33, ("M", "d"): 41}
    one = report(pages="sex").column_headers({"p": "Placebo", "d": "Drug"}, n=n)
    with pytest.warns(tr.ReportWarning, match="numbers of subjects"):
        table = one.to_gt()
    assert rows(table)[0] == ["", "Placebo", "Drug"]


def test_a_title_of_one_page_is_not_above_the_others():
    one = report(pages="sex").title("Table 1", "Sex {sex}").add_footnote("Of {sex}.")
    with pytest.warns(tr.ReportWarning, match="titles and notes that name the page"):
        table = one.to_gt()
    found = [row[0] for row in rows(table)]
    assert found == ["Table 1", "", "sex: F", "Any", "Rash", "sex: M", "Any"]


def test_a_browser_gets_no_spaces_that_line_numbers_up():
    table = report().theme("journal").to_gt()
    assert list(table._tbl_data["p"]) == list(DATA["p"])


def test_the_frame_is_of_the_same_library():
    data = pl.from_pandas(DATA[["term", "p"]])
    table = tr.Report(data).to_gt()
    assert isinstance(table._tbl_data, pl.DataFrame)


def test_only_one_table_of_a_data_frame(plot):
    for one in (tr.Report(plot), tr.Report([DATA, DATA]), tr.one_page([DATA])):
        with pytest.raises(tr.ReportError, match="needs one table of a data frame"):
            one.to_gt()


def test_latex_keeps_the_indent_and_the_lines_of_a_label():
    one = report(indent="level").column_headers({"p": "Placebo\n(N=53)", "d": "Drug"})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        text = one.to_gt().as_latex()
    (rash,) = [line for line in text.splitlines() if "Rash" in line]
    assert rash.startswith("\\hspace*{1em}Rash")
    assert "Placebo (N=53)" in text
    assert "hspace" not in next(x for x in text.splitlines() if x.startswith("Any"))


def test_the_indent_is_still_there_when_the_table_comes_back(tmp_path):
    tr.Report(report(indent="level").to_gt()).save(tmp_path / "t.docx")
    with zipfile.ZipFile(tmp_path / "t.docx") as file:
        words = file.read("word/document.xml").decode()
    left = [
        int(re.search(r'<w:(?:left|start) w:w="(\d+)"', cell)[1])
        for cell in re.findall(r"<w:tc>.*?</w:tc>", words, re.DOTALL)
        if re.search(">(Any|Rash)<", cell)
    ]
    assert left[1] > left[0] == left[2]


def test_a_name_that_goes_over_the_numbers_stays_a_row():
    """``Sex, n (%)`` was lost: its cell reaches over those of the numbers."""
    data = pd.DataFrame(
        {
            "label": ["Sex, n (%)", "Male", "Race, n (%)", "White"],
            "level": [0, 1, 0, 1],
            "p": ["", "33 (38.4)", "", "78 (90.7)"],
            "d": ["", "37 (51.4)", "", "62 (86.1)"],
        }
    )
    told = Told(data, row_labels="label", indent="level", wide_rows=[0, 2])
    names = [*data["label"]]
    table = tr.Report(told).to_gt()
    found = [row[0] for row in rows(table) if row and row[0] in names]
    assert found == names
    text = tr.Report(told).to_gt().as_latex()
    assert all(name.split(",")[0] in text for name in names)
