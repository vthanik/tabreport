"""Notes directly below the table and not at the bottom of the page."""

import json
import re

import matplotlib
import pandas as pd
import pytest
from great_tables import GT
from readers import docx_parts, docx_rows, pdf_lines, pdf_words, rtf_rows

import tabreport as tr

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def table(rows=5):
    data = pd.DataFrame({"id": [f"S-{i:02}" for i in range(1, rows + 1)]})
    data["value"] = range(100, 100 + rows)
    return (
        tr.Report(data, columns={"id": "Subject", "value": "ALT"})
        .title("T")
        .footnote("Source: ADLB.", position="first")
        .footnote("Unit: U/L.", columns="value")
        .page(footnote_place="table")
    )


def places(raw, page=0):
    return {w["text"]: w for w in pdf_words(raw)[page]}


def test_the_notes_follow_the_last_row(made):
    at = places(made(table(), "pdf"))
    assert 0 < at["Source:"]["top"] - at["S-05"]["bottom"] < 8
    assert 0 < at["Unit:"]["top"] - at["Source:"]["bottom"] < 8
    # As the text of the first column.
    assert at["Source:"]["x0"] == pytest.approx(at["S-05"]["x0"], abs=0.1)


def test_without_it_they_stand_at_the_bottom_of_the_page(made):
    for report in (table().page(footnote_place="page"), table().page(font_size=10)):
        at = places(made(report, "pdf"))
        far = at["Source:"]["top"] - at["S-05"]["bottom"]
        assert (far > 200) == (report._says.footnote_place == "page")


def test_word_and_rtf_have_them_in_the_table(made):
    rows = docx_rows(made(table(), "docx"))
    assert [row[0] for row in rows[-3:]] == ["S-05", "Source: ADLB.", "a Unit: U/L."]
    parts = docx_parts(made(table(), "docx"))
    assert not any(name.startswith("word/footer") for name in parts)
    # No page starts with the notes.
    assert parts["word/document.xml"].count("<w:keepNext/>") == 2 + 1
    rows = rtf_rows(made(table(), "rtf"))
    assert [row[0].strip() for row in rows[-3:-1]] == ["S-05", "Source: ADLB."]
    assert "\\footer" not in made(table(), "rtf").decode()


def test_a_long_table_has_them_once_and_never_alone(made):
    for rows in range(28, 36):
        pages = [" ".join(page) for page in pdf_lines(made(table(rows), "pdf"))]
        assert sum(page.count("Source: ADLB.") for page in pages) == 1
        assert f"S-{rows}" in pages[-1] and "Source: ADLB." in pages[-1]


def test_every_page_has_them_with_rows_per_page(made):
    pages = pdf_lines(made(table(10).page(rows_per_page=4), "pdf"))
    assert [sum("Source" in line for line in page) for page in pages] == [1, 1, 1]


def test_the_line_and_the_space_above_the_notes_go_with_them(made):
    report = table().page(lines={"footnote": "2pt red"}, spacing={"footnote": (2, 0)})
    at = places(made(report, "pdf"))
    # Two empty lines and the line itself.
    assert 20 < at["Source:"]["top"] - at["S-05"]["bottom"] < 26
    text = docx_parts(made(report, "docx"))["word/document.xml"]
    assert text.count('w:color="FF0000"') == 1


def test_a_figure_and_a_great_tables_table(made):
    plot, axes = plt.subplots(figsize=(6, 2))
    axes.plot([1, 2])
    page = {"footnote_place": "table"}
    figure = tr.figure(plot, width=4).footnote("Line: mean.").page(**page)
    below = places(made(figure, "pdf"))["Line:"]["top"]
    # The margin and the plot, which is 4 in wide and a third as high.
    assert below == pytest.approx(72 + 4 / 3 * 72, abs=8)
    own = GT(pd.DataFrame({"a": ["x"], "wide": ["enough"]})).tab_source_note("GT.")
    at = places(made(tr.Report(own).footnote("Mine.").page(**page), "pdf"))
    assert at["x"]["top"] < at["GT."]["top"] < at["Mine."]["top"] < at["x"]["top"] + 45
    plt.close(plot)


@pytest.mark.parametrize("kind", ["pdf", "docx", "rtf"])
def test_a_page_with_several_parts(made, kind):
    parts = [table(3), table(4).footnote("Second.")]
    report = tr.one_page([parts]).title("Both")
    assert report._says.footnote_place == "table"
    raw = made(report, kind)
    if kind == "pdf":
        at = places(raw)
        assert 0 < at["Source:"]["top"] - at["S-04"]["bottom"] < 12
        assert at["Second."]["top"] < at["S-04"]["bottom"] + 40
    elif kind == "docx":
        parts = docx_parts(raw)
        assert "Second." in parts["word/document.xml"]
        assert "</w:tbl><w:tbl>" not in parts["word/document.xml"]
    else:
        assert raw.count(b"Second.") == 1 and b"\\footer" not in raw


def test_notes_on_their_own_page_stay_there(made):
    pages = pdf_lines(made(table().footnote("Long.", own_page=True), "pdf"))
    assert len(pages) == 2 and pages[1] == ["T", "Long."]


@pytest.mark.parametrize("target", ["docx", "typst"])
def test_quarto_has_the_notes_once(tmp_path, monkeypatch, target):
    file = tmp_path / "info.json"
    file.write_text(json.dumps({"format": {"identifier": {"base-format": target}}}))
    monkeypatch.setenv("QUARTO_EXECUTE_INFO", str(file))
    plot, _ = plt.subplots()
    figure = tr.figure(plot).footnote("Source: ADLB.").page(footnote_place="table")
    for report in (table(), figure, tr.one_page([figure, table()])):
        shown = report._repr_markdown_() or report._repr_html_()
        assert len(re.findall("Source: ADLB.", shown)) == 1


def test_a_wrong_word():
    with pytest.raises(tr.ReportError, match=r"footnote_place= must be one of"):
        table().page(footnote_place="below")
