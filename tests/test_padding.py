"""Space inside the cells."""

import io

import pandas as pd
import pytest
from readers import docx_parts, pdf_words

import tabular_report as tr

DATA = pd.DataFrame({"a": ["one", "two", "three"], "b": ["x", "y", "z"]})


def looks(report, row=0, column=0):
    return report._paged(report._says)[0].body[row].cells[column].look


def words(report):
    out = io.BytesIO()
    report.save(out, format="pdf")
    return {w["text"]: w for w in pdf_words(out.getvalue())[0]}


def test_one_number_is_for_all_sides_and_a_dictionary_for_some():
    report = tr.Report(DATA).style(padding=4).style(columns="b", padding={"left": 9})
    first, second = looks(report), looks(report, 0, 1)
    assert (first.pad_top, first.pad_right, first.pad_bottom, first.pad_left) == (
        4,
    ) * 4
    assert (second.pad_top, second.pad_right, second.pad_left) == (4, 4, 9)


def test_padding_makes_rows_higher_and_columns_wider():
    plain, wide = words(tr.Report(DATA)), words(tr.Report(DATA).style(padding=10))
    step = [w["two"]["top"] - w["one"]["top"] for w in (plain, wide)]
    assert step[1] - step[0] == pytest.approx(20, abs=3)
    # The text of one column does not come nearer to that of the next.
    room = [w["x"]["x0"] - w["three"]["x1"] for w in (plain, wide)]
    assert room[1] == pytest.approx(20, abs=1.5) and room[0] < 13


def test_the_labels_stay_above_their_columns():
    for pad in (0, 2, 15):
        found = words(tr.Report(DATA).style(padding={"left": pad, "right": pad}))
        assert found["a"]["x0"] == pytest.approx(found["one"]["x0"], abs=0.3)
    # A style for some rows moves only these.
    found = words(tr.Report(DATA).style(rows={"a": "two"}, padding={"left": 20}))
    assert found["a"]["x0"] == pytest.approx(found["one"]["x0"], abs=0.3)
    assert found["two"]["x0"] - found["one"]["x0"] == pytest.approx(14.6, abs=0.1)


def test_the_line_of_a_section_starts_where_its_column_does():
    data = DATA.assign(sex="F")
    report = tr.Report(data, columns=["a", "b"]).split_by("sex", label="Sex: {sex}")
    found = words(report.style(padding={"left": 30}))
    assert found["Sex:"]["x0"] == pytest.approx(found["one"]["x0"], abs=0.1)


def test_padding_of_the_header():
    report = tr.Report(DATA).style(part="header", padding={"top": 12})
    look = report._paged(report._says)[0].header[0].cells[0].look
    assert (look.pad_top, look.pad_bottom) == (12, 3)
    assert looks(report).pad_top is None
    back = report.style(part="header", padding=None)
    look = back._paged(back._says)[0].header[0].cells[0].look
    assert (look.pad_top, look.pad_bottom) == (3, 3)


def test_none_takes_the_padding_back():
    report = tr.Report(DATA)
    assert looks(report.style(padding=7).style(padding=None)) == looks(report)


def test_padding_in_word():
    out = io.BytesIO()
    tr.Report(DATA).style(padding=3).save(out, format="docx")
    xml = docx_parts(out.getvalue())["word/document.xml"]
    row = xml[xml.rindex("<w:tr>") :]
    # 3 pt are 60. Of the space below, 20 belong to the paragraph.
    for side, size in {"top": 60, "left": 60, "bottom": 40, "right": 60}.items():
        assert row.count(f'<w:{side} w:w="{size}" w:type="dxa"/>') == 2


@pytest.mark.parametrize(
    "bad", [-1, "3", True, {"up": 1}, {"top": -1}, {"top": "2"}, {}]
)
def test_wrong_padding(bad):
    with pytest.raises(tr.TabularReportError, match="padding="):
        tr.Report(DATA).style(padding=bad)


def test_padding_is_only_for_cells():
    with pytest.raises(
        tr.TabularReportError, match="padding= cannot be used with a title"
    ):
        tr.Report(DATA).title("T").style(part="title", padding=3)
