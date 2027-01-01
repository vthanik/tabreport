"""N inside the table, beside "Women" or behind "Hour 0": ``section_labels(n=)``."""

import io
import re
import warnings

import pandas as pd
import pytest
from openpyxl import load_workbook
from readers import docx_rows, html_rows, pdf_lines, rtf_rows
from seen import Told, column_labels, looks, pages, texts

import tabreport as tr

EVENTS = pd.DataFrame(
    {
        "sex": ["Women", "Women", "Men", "Men"],
        "term": ["Any event", "Rash", "Any event", "Rash"],
        "p": ["40 (75.5)", "6 (11.3)", "20 (60.6)", "1 ( 3.0)"],
        "d": ["33 (94.3)", "11 (31.4)", "30 (81.1)", "4 (10.8)"],
    }
)
SIZES = {"sex": {"p": [53, 53, 33, 33], "d": [35, 35, 37, 37]}}
OWN = [
    ("column_labels", ({"p": "Placebo", "d": "Drug"},), {}),
    (
        "column_labels",
        (),
        {"n": {"Placebo": 86, "Drug": 72}, "n_text": "(N={n})\nn (%)"},
    ),
]


def by_sex(*steps, cells=SIZES, **said):
    """A section for women and one for men, each with its N in the columns."""
    said = {"row_labels": "term", "sections": ["sex"], "own_steps": OWN} | said
    return Told(EVENTS, section_cells=cells, steps=[*steps], **said)


def beside(report):
    """What stands in the lines with the names of the sections."""
    return [
        [cell.plain for cell in row.cells]
        for row in pages(report)[0].body
        if row.kind == "group"
    ]


SUBGROUPS = pd.DataFrame(
    {
        "label": ["Sex", "Women", "Any event", "Men", "Any event"],
        "indent": [0, 1, 2, 1, 2],
        "p": ["", "", "40 (75.5)", "", "20 (60.6)"],
        "d": ["", "", "33 (94.3)", "", "30 (81.1)"],
    }
)
ROWS = {"p": [None, 53, None, 33, None], "d": [None, 35, None, 37, None]}


def subgroups(row_n=ROWS, **said):
    """The same without sections: N stands in rows of the data."""
    said = {"row_labels": "label", "indent": "indent", "own_steps": OWN} | said
    return Told(SUBGROUPS, row_n=row_n, **said)


DEFAULT = [["Women", "(N=53)", "(N=35)"], ["Men", "(N=33)", "(N=37)"]]
SPACED = [["Women", "N = 53", "N = 35"], ["Men", "N = 33", "N = 37"]]
BARE = [["Women", "53", "35"], ["Men", "33", "37"]]
NONE = [["Women"], ["Men"]]


def test_a_number_prints_as_the_text_did():
    words = {"sex": {k: [f"(N={n})" for n in own] for k, own in SIZES["sex"].items()}}
    numbers, text = tr.Report(by_sex()), tr.Report(by_sex(cells=words))
    assert beside(numbers) == beside(text) == DEFAULT
    assert pages(numbers) == pages(text)
    filled = SUBGROUPS.assign(
        p=["", "(N=53)", "40 (75.5)", "(N=33)", "20 (60.6)"],
        d=["", "(N=35)", "33 (94.3)", "(N=37)", "30 (81.1)"],
    )
    text = Told(filled, row_labels="label", indent="indent", own_steps=OWN)
    assert pages(tr.Report(subgroups())) == pages(tr.Report(text))


def test_n_in_the_body_follows_the_text_of_the_labels():
    words = {"n_text": "N = {n}\nn (%)"}
    ours = tr.Theme().column_labels(**words)
    for report in (
        tr.Report(by_sex()).column_labels(**words),
        tr.Report(by_sex(("column_labels", (), words))),
        tr.Report(by_sex()).theme(ours),
        tr.Report([by_sex()]).column_labels(**words),
        tr.Report([by_sex()]).theme(ours),
    ):
        assert beside(report) == SPACED
        assert column_labels(report)[-1][1] == "Placebo\nN = 86\nn (%)"
    # A text for one label is not for the rows, which have several columns.
    one = tr.Report(by_sex()).column_labels(columns="Drug", n_text="all {n}")
    assert beside(one) == DEFAULT
    # Nor is the text that the object writes by itself.
    own = [OWN[0], ("column_labels", (), {**OWN[1][2], "n_text": "all {n}"})]
    assert beside(tr.Report(by_sex(own_steps=own))) == DEFAULT


def test_n_in_the_body_can_have_a_text_of_its_own():
    report = tr.Report(by_sex())
    bare = report.section_labels(n_text="{n}")
    assert beside(bare) == BARE
    assert column_labels(bare) == column_labels(report)
    # Wherever the text of the labels is said.
    assert beside(bare.column_labels(n_text="N = {n}")) == BARE
    assert beside(report.theme(tr.Theme().section_labels(n_text="{n}"))) == BARE
    assert beside(tr.Report([by_sex()]).section_labels(n_text="{n}")) == BARE
    assert beside(bare.section_labels(n_text="N = {n}")) == SPACED


def test_n_in_the_body_can_go():
    report = tr.Report(by_sex())
    gone = report.section_labels(n=False)
    assert beside(gone) == NONE
    assert column_labels(gone) == column_labels(report)
    assert beside(gone.section_labels(n=True)) == DEFAULT
    assert beside(gone.section_labels(n_text="{n}")) == BARE
    assert beside(gone.section_labels(bold=False)) == NONE
    # It is the 100 % of the rows below it, so the labels do not take it away.
    assert beside(report.column_labels(n=False)) == DEFAULT
    none = tr.Theme().column_labels(n=False)
    assert beside(report.theme(none)) == DEFAULT


@pytest.mark.parametrize(
    ("words", "right"),
    [
        ({"n": 53}, r"n=.*True or False"),
        ({"n_text": "N"}, r"n_text= needs \{n\}"),
        ({"n_text": "{n}", "sections": "Women"}, "n_text= is for all sections"),
        ({"n": False, "sections": "Women"}, "n= is for all sections"),
    ],
)
def test_wrong_words_for_n_in_the_body(words, right):
    with pytest.raises(tr.ReportError, match=right):
        tr.Report(by_sex()).section_labels(**words)


def test_rows_without_sections_have_the_same_words():
    report = tr.Report(subgroups())

    def sizes(one):
        return [row[1:] for row in texts(one)[1::2]]

    assert sizes(report) == [["(N=53)", "(N=35)"], ["(N=33)", "(N=37)"]]
    said = report.column_labels(n_text="N = {n}")
    assert sizes(said) == [["N = 53", "N = 35"], ["N = 33", "N = 37"]]
    for bare in (
        report.section_labels(n_text="{n}"),
        report.theme(tr.Theme().section_labels(n_text="{n}")),
        tr.Report([subgroups()]).section_labels(n_text="{n}", bold=True),
    ):
        assert sizes(bare) == [["53", "35"], ["33", "37"]]
    assert sizes(report.section_labels(n=False)) == [["", ""], ["", ""]]
    with pytest.raises(tr.ReportError, match="this table has no sections"):
        pages(report.section_labels(bold=True))


def test_n_behind_a_label():
    data = pd.DataFrame({"label": ["Hour 0", "Mean"], "p": ["", "5"]})
    said = Told(data, row_labels="label", row_n={"label": [5, None]})
    report = tr.Report(said)
    assert [row[0] for row in texts(report)] == ["Hour 0 (N=5)", "Mean"]
    words = tr.markdown("*N* = {n}")
    leaning = report.section_labels(n_text=words)
    (cell, _), *_ = (row.cells for row in pages(leaning)[0].body)
    assert cell.plain == "Hour 0 N = 5"
    assert [p.text for p in cell.text if p.look and p.look.italic] == ["N"]
    bold = report.cells(rows="Hour 0 (N=5)", bold=True)
    assert looks(bold, "bold")[0][0]


def test_n_behind_the_name_of_a_section():
    cells = {"sex": {"sex": [53, 53, 33, 33]}}
    report = tr.Report(by_sex(cells=cells))
    assert beside(report) == [["Women (N=53)"], ["Men (N=33)"]]
    words = tr.markdown("*N* = {n}")
    leaning = report.column_labels(n_text=words)
    assert beside(leaning) == [["Women N = 53"], ["Men N = 33"]]
    row = next(r for r in pages(leaning)[0].body if r.kind == "group")
    italic = [p.text for p in row.cells[0].text if p.look and p.look.italic]
    assert italic == ["N"]
    column = leaning.section_labels(own_column=True)
    assert [row[0] for row in texts(column) if row[0]] == ["Women N = 53", "Men N = 33"]
    assert beside(report.section_labels(n=False)) == NONE
    pytest.importorskip("great_tables")
    assert "Women N = 53" in leaning.to_gt().as_raw_html()


def test_different_n_beside_a_name_in_a_column_can_be_left_out():
    cells = {"sex": {"p": [53, 53, 33, 33], "d": [35, 35, 37, 37]}}
    report = tr.Report(by_sex(cells=cells))
    with pytest.raises(tr.ReportError, match=r"own_column=True, n=False\)"):
        pages(report.section_labels(own_column=True))
    column = report.section_labels(own_column=True, n=False)
    assert [row[0] for row in texts(column) if row[0]] == ["Women", "Men"]


def test_n_is_no_number_of_the_cells():
    one = {"p": {"percent": 75.5}, "d": {"percent": 94.3}}
    table = subgroups(numbers=[{}, {}, one, {}, one])
    report = tr.Report(table).section_labels(n_text="{n}")
    for when in ({"percent": ">=50"}, "missing"):
        hit = report.cells(columns=["p"], rows="Women", when=when, text="x")
        assert texts(hit)[1] == ["Women", "53", "35"]
    # It stands in the middle, and the numbers stand as they stood.
    before, after = (pages(one)[0].body for one in (tr.Report(subgroups()), report))
    assert [row.cells for row in before[2::2]] == [row.cells for row in after[2::2]]


def test_a_text_for_an_n_that_no_row_has_says_so():
    plain = tr.Report(EVENTS, row_labels="term", sections="sex")
    flat = tr.Report(EVENTS, row_labels="term")
    for report in (plain, flat, tr.Report([plain, flat])):
        with pytest.warns(tr.ReportWarning, match=r"section_labels\(\): n_text=.*no"):
            pages(report.section_labels(n_text="{n}"))
    # In a theme, or for a list with one that has it, it is for the others.
    pages(plain.theme(tr.Theme().section_labels(n_text="{n}")))
    both = tr.Report([plain, by_sex(own_steps=[])]).section_labels(n_text="{n}")
    got = [row for page in pages(both) for row in page.body if row.kind == "group"]
    assert [[c.plain for c in row.cells] for row in got] == [*NONE, *BARE]
    # A table with N only in its rows needs no n= for the text of the labels.
    alone = tr.Report(by_sex(own_steps=[])).column_labels(n_text="N = {n}")
    assert beside(alone) == SPACED
    assert beside(tr.Report([alone]).column_labels(n_text="{n}")) == SPACED
    assert beside(tr.Report([by_sex(own_steps=[])]).column_labels(n_text="{n}")) == (
        BARE
    )


@pytest.mark.parametrize(
    ("said", "right"),
    [
        ({"row_n": {"x": [1] * 4}}, "row_n.*'x'"),
        ({"row_n": {"p": [1]}}, "'p' has 1 number.*4 rows"),
        ({"row_n": {"p": ["(N=1)"] * 4}}, "whole number.*None"),
        ({"cells": {"sex": {"p": [1.5] * 4}}}, "a text or a whole number"),
    ],
)
def test_wrong_numbers_of_an_object(said, right):
    with pytest.raises(tr.ReportError, match=right):
        pages(tr.Report(by_sex(**said)))


def load(raw):
    return load_workbook(io.BytesIO(raw)).worksheets[0].iter_rows()


READ = {
    "html": lambda raw: html_rows(raw.decode()),
    "rtf": rtf_rows,
    "docx": docx_rows,
    "pdf": lambda raw: [[" ".join(line)] for line in pdf_lines(raw)],
    "xlsx": lambda raw: [[c.value for c in r] for r in load(raw)],
}


@pytest.mark.parametrize("told", [by_sex, subgroups])
@pytest.mark.parametrize("kind", READ)
def test_every_file_prints_the_text_of_n(kind, told, made):
    report = tr.Report(told()).section_labels(n_text=tr.markdown("*N* = {n}"))
    found = [" ".join(map(str, row)) for row in READ[kind](made(report, kind))]
    text = "\n".join(re.sub(r"[\s\u00a0\u2007]+", " ", one) for one in found)
    assert "Women N = 53 N = 35" in text
    assert "(N=86)" in text


def test_a_latex_file_prints_the_text_of_n(made):
    report = tr.Report(subgroups()).section_labels(n_text=tr.markdown("*N* = {n}"))
    assert r"\textit{N} = 53 & \textit{N} = 35" in made(report, "tex").decode()


def test_the_text_of_n_moves_no_column():
    data = pd.DataFrame({"label": ["Women", "Rash"], "p": ["", "40"]})
    table = Told(data, row_labels="label", row_n={"p": [53, None]})
    report = tr.Report(table)
    sides = [
        [row.cells[1].look.align for row in pages(one)[0].body]
        for one in (report, report.section_labels(n_text="{n}"))
    ]
    assert sides[0] == sides[1]


def as_gt(report):
    """The rows of the table for great_tables: its groups, and the texts of each row."""
    table = report.to_gt()
    frame = table._tbl_data
    return [list(row) for row in frame.itertuples(index=False)]


def test_latex_prints_a_section_with_its_n_as_a_row(tmp_path):
    report = tr.Report(by_sex())
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        report.save(tmp_path / "table.tex")
    text = (tmp_path / "table.tex").read_text(encoding="utf-8")
    lines = [" ".join(line.split()) for line in text.splitlines()]
    women = r"\textbf{Women} & \textbf{(N=53)} & \textbf{(N=35)} \\"
    men = r"\textbf{Men} & \textbf{(N=33)} & \textbf{(N=37)} \\"
    assert women in lines and men in lines
    assert not any("multicolumn{3}" in line for line in lines)
    below = lines[lines.index(women) + 1]
    assert below.startswith(r"\hspace*{1em}")


def test_great_tables_gets_a_section_with_its_n_as_a_row():
    found = as_gt(tr.Report(by_sex()))
    assert found[0] == ["Women", "(N=53)", "(N=35)"]
    assert [row[0] for row in found].count("Men") == 1
    assert all(len(row) == 3 for row in found)


def test_without_n_a_section_stays_a_group_of_great_tables():
    found = as_gt(tr.Report(by_sex(cells={})))
    assert {row[3] for row in found} == {"Women", "Men"}
    hidden = tr.Report(by_sex()).section_labels(n=False)
    assert as_gt(hidden) == found


def test_sections_in_sections_and_pages_with_n_beside_the_name():
    data = pd.concat([EVENTS.assign(week="Week 1"), EVENTS.assign(week="Week 2")])
    sizes = {"sex": {"p": [53, 53, 33, 33] * 2, "d": [35, 35, 37, 37] * 2}}
    said = {"row_labels": "term", "section_cells": sizes}
    within = as_gt(tr.Report(Told(data, sections=["week", "sex"], **said)))
    assert within[:3] == [
        ["Week 1", "", ""],
        ["Women", "(N=53)", "(N=35)"],
        ["Any event", "40 (75.5)", "33 (94.3)"],
    ]
    paged = as_gt(tr.Report(Told(data, sections=["sex"], pages=["week"], **said)))
    assert paged[0] == ["Women", "(N=53)", "(N=35)", "week: Week 1"]
    assert {row[3] for row in paged} == {"week: Week 1", "week: Week 2"}


def test_an_empty_text_takes_a_line_of_the_labels_away():
    report = tr.Report(by_sex()).texts({"n (%)": ""})
    assert column_labels(report) == [["", "Placebo\n(N=86)", "Drug\n(N=72)"]]
    later = report.column_labels(n_text="N = {n}\nn (%)")
    assert column_labels(later) == [["", "Placebo\nN = 86", "Drug\nN = 72"]]
    two = tr.Report(EVENTS, row_labels="term", sections="sex").column_labels(
        {"p": "Placebo\nn (%)", "d": "n (%)"}
    )
    assert column_labels(two.texts({"n (%)": ""})) == [["", "Placebo", ""]]
