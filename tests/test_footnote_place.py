"""Where the notes stand: at the bottom of each page, or below the table."""

import json
import re

import matplotlib
import pandas as pd
import pytest
from great_tables import GT
from readers import docx_parts, pdf_lines, pdf_words

import tabreport as tr

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def table(rows=5):
    data = pd.DataFrame({"id": [f"S-{i:02}" for i in range(1, rows + 1)]})
    data["value"] = range(100, 100 + rows)
    return (
        tr.Report(data)
        .column_headings({"id": "Subject", "value": "ALT"})
        .title("T")
        .add_footnote("Source: ADLB.")
        .add_footnote("Unit: U/L.", columns="value")
    )


def places(raw, page=0):
    return {w["text"]: w for w in pdf_words(raw)[page]}


def test_they_stand_at_the_bottom_of_every_page(made):
    at = places(made(table(), "pdf"))
    assert at["Source:"]["top"] - at["S-05"]["bottom"] > 200
    found = pdf_lines(made(table(60), "pdf"))
    assert [sum("Source" in line for line in page) for page in found] == [1, 1]


def test_the_notes_of_a_great_tables_table_stand_with_ours(made):
    own = GT(pd.DataFrame({"a": ["x"], "wide": ["enough"]})).tab_source_note("GT.")
    at = places(made(tr.Report(own).add_footnote("Mine."), "pdf"))
    assert at["x"]["top"] < at["GT."]["top"] < at["Mine."]["top"]


@pytest.mark.parametrize("kind", ["pdf", "docx", "rtf"])
def test_the_notes_of_all_parts_stand_together(made, kind):
    parts = [table(3), table(4).add_footnote("Second.")]
    raw = made(tr.one_page([parts]).title("Both"), kind)
    if kind == "pdf":
        (page,) = pdf_lines(raw)
        # The raised mark stands on a line of its own for the reader.
        assert page[-4:] == ["Source: ADLB.", "a", "Unit: U/L.", "Second."]
    elif kind == "docx":
        parts = docx_parts(raw)
        assert parts["word/footer1.xml"].count("Second.") == 1
        assert parts["word/footer1.xml"].count("Source: ADLB.") == 1
    else:
        assert raw.count(b"Second.") == raw.count(b"Source: ADLB.") == 1


@pytest.mark.parametrize("target", ["docx", "typst"])
def test_quarto_has_the_notes_once(tmp_path, monkeypatch, target):
    file = tmp_path / "info.json"
    file.write_text(json.dumps({"format": {"identifier": {"base-format": target}}}))
    monkeypatch.setenv("QUARTO_EXECUTE_INFO", str(file))
    plot, _ = plt.subplots()
    figure = tr.Report(plot).add_footnote("Source: ADLB.")
    for report in (table(), figure, tr.one_page([figure, table()])):
        shown = report._repr_markdown_() or report._repr_html_()
        assert len(re.findall("Source: ADLB.", shown)) == 1


LONG = "This note is longer than the table, and goes on beside it."


@pytest.mark.parametrize("place", ["left", "center", "right"])
def test_the_notes_begin_below_the_left_edge_of_the_table(made, place):
    report = table().add_footnote(LONG).page(align=place)
    at = places(made(report, "pdf"))
    left = at["S-01"]["x0"] - at["Source:"]["x0"]
    if place == "right":  # the notes need half of the page
        assert left > 50
    else:
        assert 0 <= left < 10
    assert at["Source:"]["x0"] == pytest.approx(at["This"]["x0"])
    assert at["This"]["top"] == at["longer"]["top"] == at["beside"]["top"]

    twips = round(20 * (at["Source:"]["x0"] - 72))
    foot = docx_parts(made(report, "docx"))["word/footer1.xml"]
    found = [int(x) for x in re.findall(r'TabularFoot"/>.*?w:left="(\d+)"', foot)]
    text = made(report, "rtf").decode("ascii")
    rtf = [int(x) for x in re.findall(r"\\li(\d+)[^{}]*(?=Source|This)", text)]
    if place == "left":
        assert twips == 0 and not found and not rtf
    else:
        assert found and {*found} == {*rtf}
        assert found[0] == pytest.approx(twips, abs=1)


def test_the_notes_of_a_wide_table_begin_at_the_margin(made):
    wide = pd.DataFrame({f"column {i}": ["a long text" * 2] for i in range(5)})
    at = places(made(tr.Report(wide).add_footnote("Note."), "pdf"))
    assert at["Note."]["x0"] == pytest.approx(72, abs=6)
