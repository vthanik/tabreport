"""``theme("fda")``, and the lines between row groups that it draws.

The look is that of the tables in "Standard Safety Tables and Figures: Integrated
Guide" of the FDA, version 2.0: one bold title at the left, headers and numbers at the
right, a line above each block and no empty rows.
"""

import io

import openpyxl
import pandas as pd
import pdfplumber
import pytest
from readers import docx_parts
from seen import column_headers, pages, table_of

import tabreport as tr

BLOCKS = pd.DataFrame(
    {
        "label": ["Sex, n (%)", "Male", "Female", "Age", "Mean (SD)", "Male", "Any"],
        "level": [0, 1, 1, 0, 1, 1, 0],
        "drug": ["", "37 (51.4)", "35 (48.6)", "", "73.8 (7.94)", "1 (1.4)", "72"],
        "placebo": ["", "33 (38.4)", "53 (61.6)", "", "75.2 (8.59)", "0", "86"],
    }
)
GROUPS = pd.DataFrame(
    {
        "sex": ["Women", "Women", "Men", "Men", "Men"],
        "visit": ["Week 1", "Week 2", "Week 1", "Week 1", "Week 2"],
        "stat": ["Mean", "Mean", "Mean", "SD", "Mean"],
        "drug": ["1.5", "2.5", "3.5", "0.25", "4.5"],
    }
)


def blocks(**words):
    return tr.Report(BLOCKS, row_labels="label", indent="level", **words)


def groups(**words):
    return tr.Report(GROUPS, row_labels="stat", row_groups=["sex", "visit"], **words)


def ruled(report):
    """The names of the rows with a line above all their cells."""
    return [
        row.cells[0].plain.strip()
        for table in pages(report)
        for row in table.body
        if all(cell.look.border_top for cell in row.cells)
    ]


def lined(report):
    return report.borders("between row groups")


def test_a_line_above_each_block_goes_by_the_block_and_not_by_its_name():
    # "Male" stands in two blocks, and begins none of them.
    assert ruled(lined(blocks())) == ["Age", "Any"]
    assert ruled(blocks()) == []
    assert ruled(lined(blocks()).borders("between row groups", visible=False)) == []
    # It can stand in a theme, which cannot name the rows of a table.
    assert ruled(blocks().theme(lined(tr.Theme()))) == ["Age", "Any"]


def test_only_the_outer_groups_have_a_line():
    assert ruled(lined(groups())) == ["Men"]
    hidden = lined(groups()).row_groups("sex", visible=False)
    assert len(ruled(hidden)) == 1
    column = lined(groups(layout="tabular"))
    assert ruled(column) == ["Men"]


def test_the_line_takes_the_place_of_the_empty_line_or_stands_below_it():
    bare = lined(blocks()).blank_lines(visible=False)
    assert ruled(bare) == ["Age", "Any"]
    assert not [row for row in table_of(bare).body if row.kind == "blank"]
    assert [row for row in table_of(lined(blocks())).body if row.kind == "blank"]


def test_rows_without_blocks_have_no_line():
    flat = pd.DataFrame({"a": ["x", "y", "z"], "b": ["1", "2", "3"]})
    assert ruled(lined(tr.Report(flat, row_labels="a"))) == []


def test_plain_text_draws_the_line():
    found = str(lined(blocks()).blank_lines(visible=False)).splitlines()
    at = next(i for i, one in enumerate(found) if one.startswith("Age"))
    assert set(found[at - 1]) == {"─"} and len(found[at - 1]) == len(found[0])
    # So it does for a line that a step draws above whole rows.
    one = str(blocks().borders("above", rows="Any")).splitlines()
    at = next(i for i, line in enumerate(one) if line.startswith("Any"))
    assert set(one[at - 1]) == {"─"}
    some = str(blocks().borders("above", rows="Any", columns="drug")).splitlines()
    at = next(i for i, line in enumerate(some) if line.startswith("Any"))
    assert not some[at - 1].strip()


def test_every_file_draws_the_line(tmp_path):
    report = blocks().theme("fda")
    report.save(tmp_path / "t.pdf")
    with pdfplumber.open(tmp_path / "t.pdf") as pdf:
        # Above and below the headers, above two blocks, and below the table.
        assert len({round(x["top"]) for x in pdf.pages[0].edges}) == 5
    report.save(tmp_path / "t.docx")
    parts = docx_parts((tmp_path / "t.docx").read_bytes())
    body = parts["word/document.xml"]
    row = body[body.rindex("<w:tr", 0, body.index(">Age<")) : body.index(">Age<")]
    assert '<w:top w:val="single"' in row
    report.save(tmp_path / "t.rtf")
    raw = (tmp_path / "t.rtf").read_text("latin-1")
    assert r"\clbrdrt\brdrs" in raw[raw.rindex(r"\trowd", 0, raw.index("Age")) :]
    report.save(tmp_path / "t.xlsx")
    sheet = openpyxl.load_workbook(io.BytesIO((tmp_path / "t.xlsx").read_bytes()))
    cells = {c.value: c for line in sheet.active for c in line if c.value}
    assert cells["Age"].border.top.style and not cells["Mean (SD)"].border.top.style
    html = report._repr_html_()
    at = html.index("Age</t")
    assert "border-top" in html[html.rindex("<tr", 0, at) : at]


def test_latex_draws_the_line(tmp_path):
    pytest.importorskip("great_tables")
    blocks().theme("fda").save(tmp_path / "t.tex")
    lines = (tmp_path / "t.tex").read_text().splitlines()
    above = [one.split(" & ")[0] for one in lines if one.startswith(r"\midrule ")]
    assert above == [r"\midrule Age", r"\midrule Any"]
    # Names of groups have their lines from great_tables.
    groups().theme("fda").save(tmp_path / "t.tex")
    lines = (tmp_path / "t.tex").read_text().splitlines()
    at = next(i for i, one in enumerate(lines) if "{Men" in one)
    assert lines[at - 1].startswith(r"\midrule")


def sides(table):
    header = [cell.look.align for cell in table.header[-1].cells]
    return header, [[cell.look.align for cell in row.cells] for row in table.body]


def test_headers_and_numbers_stand_at_the_right():
    table = table_of(blocks().theme("fda"))
    header, body = sides(table)
    assert header == ["left", "right", "right"]
    assert all(row == ["left", "right", "right"] for row in body)
    # As they are, without spaces that line up the decimal points.
    cells = [row.cells[1].plain for row in table.body]
    assert cells == [*BLOCKS["drug"]]
    # Text stays at the left, with its header.
    listing = pd.DataFrame({"id": ["1", "2"], "term": ["Rash", "Itch"], "day": [3, 14]})
    header, body = sides(table_of(tr.Report(listing).theme("fda")))
    assert header == ["left", "left", "right"]
    assert body[0] == ["left", "left", "right"]
    # A step of the table wins.
    own = blocks().theme("fda").cells(columns="drug", align="center")
    assert sides(table_of(own))[1][1] == ["left", "center", "right"]


def test_a_header_over_several_columns_stays_in_the_middle():
    spans = {"Week 1": ["drug", "placebo"]}
    table = table_of(blocks().column_headers(spans).theme("fda"))
    over = next(row for row in table.header if row.kind == "spanner")
    assert next(c for c in over.cells if c.plain == "Week 1").look.align == "center"


def test_the_title_is_one_bold_line_at_the_left():
    report = blocks().title("Table 2", "Demographics", "Safety population")
    table = table_of(report.theme("fda"))
    said = [("".join(p.text for p in one.text), one.look) for one in table.titles]
    assert [text for text, _ in said] == ["Table 2. Demographics", "Safety population"]
    assert all(look.align == "left" and look.bold for _, look in said)


def test_the_page_of_the_guide():
    (table,) = pages(blocks().theme("fda").add_footnote("Source: ADSL."))
    assert table.page.font == "Arial" and table.page.orientation == "landscape"
    wide = table.page.available
    assert sum(table.widths) == pytest.approx(wide, abs=0.02)
    assert not [row for row in table.body if row.kind == "blank"]


def test_names_of_groups_are_not_bold():
    table = table_of(groups().theme("fda"))
    names = [row for row in table.body if row.kind == "group"]
    assert names and not any(cell.look.bold for row in names for cell in row.cells)


def test_n_has_the_text_of_the_guide_and_journals_keep_their_brackets():
    n = {"drug": 72, "placebo": 86}
    counted = blocks().column_headers(n=n)
    for report in (counted, counted.theme("fda")):
        assert column_headers(report) == [["", "drug\nN=72", "placebo\nN=86"]]
    journal = counted.theme("journal")
    assert column_headers(journal) == [["", "drug\n(N=72)", "placebo\n(N=86)"]]
    ours = tr.Theme("journal").column_headers(n_text="N = {n}")
    assert column_headers(counted.theme(ours))[0][1] == "drug\nN = 72"


def test_median_min_max_has_small_letters():
    asked = []

    class Ages:
        def __tabreport__(self, stat_labels=None):
            asked.append(stat_labels)
            said = {"data": BLOCKS, "row_labels": "label", "indent": "level"}
            usual = {"names": {}, "visible": True, "must": []}
            return {**said, "stat_labels": stat_labels or usual}

    table_of(tr.Report(Ages()).theme("fda"))
    want = {"median (min, max)": "Median (min, max)"}
    # A table without this statistic goes on: the theme only offers the name.
    assert [(one["names"], one["must"]) for one in asked if one] == [(want, [])]


def test_a_figure_keeps_its_title_above():
    plt = pytest.importorskip("matplotlib.pyplot")
    figure, axes = plt.subplots()
    axes.plot([1, 2])
    report = tr.Report(figure, alt="A line").title("Figure 1", "Events").theme("fda")
    (table,) = pages(report)
    assert ["".join(p.text for p in one.text) for one in table.titles] == [
        "Figure 1. Events"
    ]
    plt.close(figure)


def test_the_header_of_the_row_labels_keeps_its_side():
    """It moved to the right with the headers of the numbers, away from its rows."""
    named = blocks().row_labels(header="Characteristic")
    table = table_of(named.column_headers(align="right"))
    assert [c.look.align for c in table.header[-1].cells] == ["left", "right", "right"]
    # A step that names it moves it.
    moved = named.column_headers(columns="label", align="right")
    assert table_of(moved).header[-1].cells[0].look.align == "right"


def long(rows=90):
    names = ["Any", *(f"Event {i}" for i in range(rows))]
    data = {"label": names, "drug": ["1"] * len(names)}
    return tr.Report(pd.DataFrame(data), row_labels="label").add_footnote("My source.")


def test_notes_are_below_a_short_table_and_at_the_foot_of_each_page(tmp_path):
    """The reader of page 1 of 3 did not see what the abbreviations mean."""
    path = tmp_path / "t.pdf"
    for rows, several in ((5, False), (90, True)):
        long(rows).theme("fda").save(path)
        with pdfplumber.open(path) as pdf:
            tops = [
                word["top"]
                for page in pdf.pages
                for word in page.extract_words()
                if word["text"] == "source."
            ]
            assert len(tops) == len(pdf.pages) and (len(pdf.pages) > 1) == several
            assert (min(tops) > pdf.pages[0].height / 2) == several


def test_notes_are_small_but_not_larger_than_the_table():
    def size(report):
        (table,) = pages(report.theme("fda"))
        return table.body[-1].cells[0].look.size

    assert size(long(3)) == 8
    assert size(long(3).page(fontsize=12)) == 8
    assert size(long(3).page(fontsize=7)) == 7
    assert size(long(3).page(fontsize=7).add_footnote(fontsize=8)) == 8


@pytest.mark.parametrize(
    ("first", "joined"),
    [
        *(("Table 2", True), ("Figure 14.1.1", True), ("Table 3 A", True)),
        *(("Demographics", False), ("Adverse events", False)),
        *(("Subjects with 2 events", False), ("Table 2. Ages", False)),
    ],
)
def test_only_a_number_stands_on_the_line_of_the_title(first, joined):
    table = table_of(blocks().title(first, "Safety population").theme("fda"))
    assert len(table.titles) == (1 if joined else 2)


def test_headers_of_group_columns_keep_their_side_too():
    named = groups(layout="tabular").column_headers(align="center")
    looks = [cell.look.align for cell in table_of(named).header[-1].cells]
    assert looks == ["left", "left", "left", "center"]


def test_a_typed_header_without_n_has_each_line_once():
    report = (
        blocks()
        .column_headers({"drug": "Drug\nn (%)"})
        .column_headers(n={"drug": 96, "placebo": 86}, n_text="N={n}\nn (%)")
    )
    assert column_headers(report)[0][1:] == [
        "Drug\nn (%)\nN=96",
        "placebo\nN=86\nn (%)",
    ]


def test_n_for_a_column_that_the_step_does_not_name():
    """It said: no label is called 'placebo'. Did you mean 'placebo'?"""
    report = blocks().column_headers({"drug": "Drug"}, n={"drug": 96, "placebo": 86})
    with pytest.raises(tr.ReportError, match=r"'placebo' is not one of them.*own"):
        str(report)


def test_a_group_at_the_top_of_a_later_page_has_no_line_of_its_own():
    """It has the line below the headers. Two lines would touch each other."""
    data = GROUPS.rename(columns={"sex": "part"}).assign(sex=["A", "A", "B", "B", "B"])
    shown = tr.Report(data, row_labels="stat", row_groups="sex", pages="part")
    for page in pages(shown.theme("fda")):
        assert page.body[0].kind == "group"
        assert not any(cell.look.border_top for cell in page.body[0].cells)
