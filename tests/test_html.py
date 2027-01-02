"""The view for notebooks, Quarto and the web."""

import io
import json
import re

import pandas as pd
import pytest
from examples import EXAMPLES
from great_tables import GT
from readers import docx_rows, html_read, html_rows, plain
from tables import by_sex, demo

import tabreport as tr

SMALL = pd.DataFrame({"a": ["x < y & z", "two\nlines"], "b": [1, 2]})


def words(rows):
    return [[plain(cell) for cell in row] for row in rows]


@pytest.mark.parametrize("name", EXAMPLES)
def test_the_view_has_the_rows_of_the_word_file(name, lines_as_in_r):
    report = EXAMPLES[name]()
    raw = io.BytesIO()
    report.save(raw, format="docx")
    want = words(docx_rows(raw.getvalue()))
    got = words(html_rows(report._repr_html_()))
    # Titles and notes stand apart from the rows, and Word has the notes elsewhere.
    says = report._ready()[0].says
    lines = len(says.titles)
    if len(says.leaves) == 1 and len(says.panels) < 2:
        want = want[lines + 2 :] if lines else want
        assert got[: len(want)] == want
    else:
        rows = iter(want)
        assert len(got) > 20 and all(row in rows for row in got)


def test_text_is_never_markup():
    view = tr.Report(SMALL).title("<script>1</script>")._repr_html_()
    assert "<script" not in view
    assert html_rows(view)[1:] == [["x < y & z", "1"], ["two\nlines", "2"]]


def test_the_look_stands_in_the_cells():
    view = (
        tr.Report(SMALL)
        .cells(rows={"b": 1}, columns="a", color="red")
        .borders(
            "left",
            rows={"b": 1},
            columns="a",
            linestyle="double",
            linewidth=1,
            color="navy",
        )
        .cells(columns="b", bold=True)
        .cells(rows={"b": 2}, columns="a", underline=True, italic=True)
        ._repr_html_()
    )
    cells = [a["style"] for t, a in html_read(view).tags if t == "td"]
    assert "color:#FF0000" in cells[0]
    assert "border-left:3pt double #000080" in cells[0]
    assert "color:#FF0000" not in cells[2]
    assert "font-weight:bold" in cells[1]
    assert "text-decoration:underline" in cells[2] and "font-style:italic" in cells[2]


def test_pieces_of_a_text_and_the_line_over_the_notes():
    data = pd.DataFrame({"a": ["[site](https://example.org) and **bold** x^2^"]})
    report = (
        tr.Report(data)
        .precision(tr.markdown, columns="a")
        .add_footnote("One.", "Two.")
        .borders("above footnotes", linewidth=1, color="navy")
        .theme(tr.Theme().font("Arial"))
    )
    view = report._repr_html_()
    assert '<a href="https://example.org">site</a>' in view
    assert '<span style="font-weight:bold">bold</span>' in view
    assert ">2</sup>" in view
    assert "font-family:Arial,Helvetica," in view
    assert view.count("border-top:1pt solid #000080") == 1
    assert html_rows(view)[-1] == ["One.Two."]


def test_a_link_in_a_word_table_for_quarto(quarto):
    quarto("docx")
    data = pd.DataFrame({"a": ["[site](https://example.org)"]})
    report = tr.Report(data).precision(tr.markdown, columns="a")
    assert 'HYPERLINK "https://example.org"' in report._repr_markdown_()


def test_groups_of_columns_are_below_each_other_on_a_screen():
    report = demo().page_breaks(
        column_groups=[["placebo", "drug_50"], ["drug_100", "Total"]]
    )
    assert report._repr_html_().count("<table") == 2
    assert by_sex()._repr_html_().count("<table") == 2


def test_a_wide_table_is_one_table_on_a_screen(tmp_path):
    data = pd.DataFrame({"a": ["x"], **{f"c{i}": ["100 (100.0)"] for i in range(15)}})
    report = tr.Report(data, row_labels="a")
    # A warning is an error in these tests.
    assert report._repr_html_().count("<table") == 1
    report.save(tmp_path / "t.html", tmp_path / "t.md", data=True)


def test_a_line_beside_a_column_takes_no_room_of_the_text():
    def widths(report):
        found = re.findall(r'<col style="width:([\d.]+)in"', report._repr_html_())
        return [float(width) * 72 for width in found]

    plain = tr.Report(pd.DataFrame({"a": ["x"], "b": ["217 (85.4)"], "c": ["y"]}))
    thick = plain.borders("left", columns="b", linestyle="double", linewidth=1)
    # A double line is three times as wide, and half of it stands in each column.
    more = [b - a for a, b in zip(widths(plain), widths(thick), strict=True)]
    assert more == pytest.approx([1.5, 1.5, 0], abs=0.1)


def test_a_file_is_a_whole_page(tmp_path):
    demo().save(tmp_path / "t.html")
    page = (tmp_path / "t.html").read_text("utf-8")
    assert page.startswith("<!DOCTYPE html>") and page.count("<table") == 1
    assert "<title>Table 14.1.1</title>" in page


@pytest.fixture
def quarto(tmp_path, monkeypatch):
    def say(target):
        path = tmp_path / "info.json"
        told = {"format": {"identifier": {"base-format": target}}}
        path.write_text(json.dumps(told) if target else "{")
        monkeypatch.setenv("QUARTO_EXECUTE_INFO", str(path))

    return say


@pytest.mark.parametrize("target", ["html", "revealjs", None])
def test_quarto_leaves_our_table_alone_on_the_web(quarto, target):
    quarto(target)
    assert "data-quarto-disable-processing" in demo()._repr_html_()
    assert demo()._repr_markdown_() is None


def test_quarto_gets_a_word_table_for_word(quarto):
    quarto("docx")
    report = demo().cells(columns="placebo", color="navy")
    assert report._repr_html_() is None
    block = report._repr_markdown_()
    assert block.startswith("```{=openxml}\n<w:tbl>") and block.endswith("\n```")
    # The other file has no style, link or note of ours.
    assert "w:pStyle" not in block and "r:id" not in block
    assert 'w:ascii="Courier New"' in block and 'w:val="000080"' in block
    assert "Percentages are based" in block
    # It fits between the margins of an upright page.
    width = int(block.split('<w:tblW w:w="')[1].split('"')[0])
    assert width <= 6.5 * 1440


def test_quarto_gets_indents_as_spaces_for_typst(quarto):
    quarto("typst")
    view = demo()._repr_html_()
    assert "data-quarto-disable-processing" not in view
    assert "border:0" not in view and "<caption" not in view
    assert ">\u00a0\u00a0Mean (SD)<" in view


def test_quarto_warns_about_latex(quarto):
    quarto("pdf")
    with pytest.warns(tr.ReportWarning, match="format: typst"):
        demo()._repr_html_()


def test_lines_under_two_labels_do_not_touch():
    report = EXAMPLES["lab-shift"]()
    top = re.search(r"<thead.*?</tr>", report._repr_html_())[0]
    cells = re.findall(r'<t[hd][^>]* style="([^"]*)">(.*?)</t[hd]>', top)
    lined = [cell for cell in cells if "border-bottom" in "".join(cell)]
    assert len(lined) == 2
    for look, inside in lined:
        # Inside the cell, so that the line is as wide as the room for the text.
        assert "border-bottom" not in look
        assert inside.startswith('<div style="border-bottom:0.75pt solid')
    # With lines between the columns, the line goes from one to the next.
    grid = re.search(r"<thead.*?</tr>", report.borders("all")._repr_html_())[0]
    assert "<div" not in grid


def test_the_line_under_a_label_beside_a_label_is_full():
    # In a great_tables table such a label covers both rows of the header.
    gt = GT(SMALL).tab_spanner("Number", ["b"])
    view = tr.Report(gt)._repr_html_()
    label = re.search(r'<th rowspan="2"[^>]* style="([^"]*)">(.*?)</th>', view)
    assert "border-bottom" in label[1] and "<div" not in label[2]
    assert '<div style="border-bottom' in view


def test_tables_below_each_other_have_space_between_them():
    view = EXAMPLES["page-by"]()._repr_html_()
    first, second = re.findall(r'<div class="tabreport" style="([^"]*)"', view)
    assert "margin" not in first
    assert "margin-top:3em;" in second


def test_the_view_shows_no_scrollbar_and_stands_in_the_middle():
    view = tr.Report(SMALL)._repr_html_()
    box, table = view.split("<table")[:2]
    assert "overflow-x:auto;scrollbar-width:none;" in box
    assert "margin:0 auto;" in table.split(">")[0]


def test_a_notebook_with_a_style_of_its_own_changes_no_label():
    # marimo gives labels the colour of its page, which is white in dark mode, and
    # makes a table a block, which then stands on the left.
    report = tr.Report(SMALL).column_headers(columns="b", color="navy")
    tags = html_read(report._repr_html_()).tags
    (table,) = [a["style"] for t, a in tags if t == "table"]
    assert table.startswith("display:table;") and "margin:0 auto;" in table
    plain_one, own = [a["style"].split(";") for t, a in tags if t == "th"]
    assert "color:#000000" in plain_one
    assert "color:#000080" in own and "color:#000000" not in own
    assert not any("color:#000000" in a["style"] for t, a in tags if t == "td")
