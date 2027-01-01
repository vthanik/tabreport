"""Pages without any row: the words of ``.no_data()``, and where they stand."""

import io
import json
import re

import openpyxl
import pandas as pd
import pdfplumber
import pytest
from readers import docx_parts, docx_rows, html_rows, pdf_lines, rtf_rows
from seen import Told, labels, pages, table_of

import tabreport as tr

WORDS = "No subject had an event."
LONG = " ".join(["No subject had an event that led to the end of the treatment."] * 3)
PAPER = {("letter", "landscape"): 612, ("letter", "portrait"): 792}
PAPER |= {("a4", "landscape"): 595.3, ("a4", "portrait"): 841.9}
NOBODY = pd.DataFrame({"term": [], "placebo": [], "drug": []})


def nobody(**words):
    report = tr.Report(NOBODY, row_labels="term").title("Table 1", "Events")
    return report.no_data(WORDS, **words)


def by_sex(empty=(2,), sexes=("F", "F", "M"), **more):
    """The page of the men has no row: the object of another package says so."""
    data = {"term": ["Rash", "Itch", ""], "sex": list(sexes), "n": ["1", "2", ""]}
    told = Told(pd.DataFrame(data), row_labels="term", pages="sex", **more)
    told.said["empty_rows"] = empty
    return tr.Report(told)


def seen(raw):
    """For each page of a PDF: its words with their places, and its lines across."""
    with pdfplumber.open(io.BytesIO(raw)) as file:
        return [
            (
                page.extract_text_lines(),
                sorted({round(r["top"], 1) for r in page.lines}),
            )
            for page in file.pages
        ]


def place(lines, start):
    """Top and bottom of the letters of the line that starts with ``start``."""
    (line,) = [one for one in lines if one["text"].startswith(start)]
    return line["top"], line["bottom"]


def middle(line):
    return (line[0] + line[1]) / 2


# ---- the words ----------------------------------------------------------------


def test_the_words_stand_below_the_headings_by_default():
    report = tr.Report(NOBODY, row_labels="term")
    (row,) = table_of(report).body
    assert [(c.plain, c.columns) for c in row.cells] == [("No data", 3)]
    (row,) = table_of(nobody()).body
    assert row.cells[0].plain == WORDS and row.height is None
    assert row.cells[0].look.border_bottom


@pytest.mark.parametrize("kind", ["docx", "pdf", "rtf", "xlsx", "html", "md", "png"])
@pytest.mark.parametrize("valign", ["top", "middle"])
@pytest.mark.parametrize("headings", [True, False])
def test_every_file_has_the_words(made, kind, valign, headings):
    raw = made(nobody(valign=valign, column_headings=headings), kind)
    if kind == "png":
        assert raw[:4] == b"\x89PNG"
        return
    if kind == "xlsx":
        rows = openpyxl.load_workbook(io.BytesIO(raw)).active.iter_rows()
        text = [str(c.value) for row in rows for c in row if c.value]
    elif kind == "html":
        text = [t for row in html_rows(raw.decode()) for t in row]
    elif kind == "md":
        text = re.split(r"[|<>\n]", raw.decode())
        text = [one.strip() for one in text]
    elif kind == "pdf":
        text = [line for page in pdf_lines(raw) for line in page]
        text = [word for one in text for word in (one, *one.split())]
    else:
        rows = {"docx": docx_rows, "rtf": rtf_rows}[kind](raw)
        text = [t.strip() for row in rows for t in row]
    assert WORDS in text
    assert ("placebo" in text) == headings


def test_a_second_call_changes_only_what_it_names():
    report = nobody(valign="middle").no_data("Nobody.").no_data(column_headings=False)
    table = table_of(report)
    assert table.header == () and table.body[0].cells[0].plain == "Nobody."
    assert table.body[0].height > 100
    assert table_of(report.no_data(column_headings=True)).header


def test_words_with_marks_and_line_breaks(made):
    report = nobody().no_data(tr.markdown("No *serious* event"))
    assert table_of(report).body[0].cells[0].text[1].look.italic
    lines = pdf_lines(made(nobody().no_data("Nobody.\nAt all."), "pdf"))[0]
    assert lines[-2:] == ["Nobody.", "At all."]


@pytest.mark.parametrize(
    ("words", "error"),
    [
        ({"text": ""}, r'text is empty.*\.no_data\("No subject had an event\."\)'),
        ({"text": "  "}, "text is empty"),
        ({"text": 3}, "takes text, not 3"),
        ({"valign": "bottom"}, "must be one of 'top', 'middle'"),
        ({"column_headings": "no"}, "must be True or False"),
        ({}, r'says nothing.*\.no_data\("No subject had an event\."\)'),
    ],
)
def test_wrong_words_stop(words, error):
    with pytest.raises(tr.ReportError, match=error):
        tr.Report(NOBODY).no_data(**words)


def test_texts_no_longer_has_these_words():
    report = tr.Report(NOBODY).texts({"No data": "Nobody."})
    with pytest.raises(tr.ReportError, match=r'Write \.no_data\("Nobody\."\)'):
        repr(report)
    full = tr.Report(pd.DataFrame({"a": ["x"]})).texts({"No data": ""})
    with pytest.raises(tr.ReportError, match=r'Write \.no_data\("No subject had'):
        repr(full)
    told = Told(pd.DataFrame({"a": ["No data"], "n": [""]}), row_labels="a")
    told.said["empty_rows"] = [0]
    with pytest.raises(tr.ReportError, match=r'Write \.no_data\("None\."\)'):
        repr(tr.Report(told).texts({"No data": "None."}))
    own = tr.Report(pd.DataFrame({"a": ["No data"]})).texts({"No data": "Empty"})
    assert table_of(own).body[0].cells[0].plain == "Empty"


def test_a_theme_and_an_object_can_say_it(plot):
    ours = tr.Theme().no_data("Nobody.", valign="middle", column_headings=False)
    table = table_of(tr.Report(NOBODY).theme(ours))
    assert table.body[0].cells[0].plain == "Nobody." and not table.header
    assert table_of(nobody().theme(ours)).body[0].cells[0].plain == WORDS
    assert pages(tr.Report(plot).theme(ours))
    told = Told(NOBODY, no_data="None.")
    assert table_of(tr.Report(told)).body[0].cells[0].plain == "None."
    told = Told(NOBODY, no_data={"text": "None.", "valign": "middle"})
    assert table_of(tr.Report(told)).body[0].height
    with pytest.raises(tr.ReportError, match=r"no_data\(\) is for a table"):
        repr(tr.Report(plot).no_data("Nobody."))


def test_a_list_says_it_for_those_that_did_not(plot):
    other = tr.Report(NOBODY)
    done = tr.Report([nobody(), other, plot]).no_data("Nobody.", valign="middle")
    first, second, _ = pages(done)
    assert [t.body[0].cells[0].plain for t in (first, second)] == [WORDS, "Nobody."]
    assert first.body[0].height and second.body[0].height


# ---- only pages without a row -------------------------------------------------


def test_pages_with_rows_stay_as_they_are(made):
    data = pd.DataFrame({"term": ["Rash"] * 70, "n": ["1"] * 70})
    report = tr.Report(data).title("Table 1")
    said = report.no_data(WORDS, valign="middle", column_headings=False)
    for kind in ("pdf", "docx", "rtf", "xlsx", "html", "md"):
        if kind != "xlsx":
            assert made(said, kind) == made(report, kind)
    assert pages(said) == pages(report)


def test_one_empty_page_among_others(made):
    report = by_sex().no_data(WORDS)
    women, men = pages(report)
    assert labels(report) == ["sex: F", "sex: M"]
    assert [row.cells[0].plain for row in women.body] == ["Rash", "Itch"]
    alone = tr.Report(Told(pd.DataFrame({"term": [], "n": []}), row_labels="term"))
    assert men.body == table_of(alone.no_data(WORDS)).body
    assert men.header[1:] == women.header[1:]
    short = pages(report.no_data("0"))
    assert short[1].widths == women.widths  # Only words that need more make it wider.
    done = report.no_data(valign="middle", column_headings=False)
    assert pages(done)[0] == women and len(pages(done)[1].header) == 1
    assert len(pdf_lines(made(done, "pdf"))) == 2


def test_several_empty_pages_each_have_the_words(made):
    report = by_sex(empty=(0, 1, 2), sexes=("F", "M", "X")).no_data(WORDS)
    assert labels(report) == ["sex: F", "sex: M", "sex: X"]
    for valign in ("top", "middle"):
        lines = pdf_lines(made(report.no_data(valign=valign), "pdf"))
        assert [page.count(WORDS) for page in lines] == [1, 1, 1]
    assert report.frame.empty


def test_a_table_without_any_row_knows_no_wrong_name():
    """A program for many tables names rows that one of them does not have."""
    report = by_sex(empty=(0, 1, 2))
    repr(report.cells(rows="Headache", bold=True).texts({"Rash": "Exanthema"}))
    repr(report.cells(rows={"term": "Headache"}, bold=True))
    with pytest.raises(tr.ReportError, match="no row 'Headache'"):
        repr(by_sex().cells(rows="Headache", bold=True))


def test_a_section_without_records_has_the_words_in_a_row():
    data = {"part": ["Age", "Events"], "term": ["Mean", ""], "n": ["60", ""]}
    told = Told(pd.DataFrame(data), row_labels="term", sections="part")
    told.said["empty_rows"] = [1]
    report = tr.Report(told)
    for words, text in (({}, "No data"), ({"text": WORDS, "valign": "middle"}, WORDS)):
        table = table_of(report.no_data(**words) if words else report)
        rows = [[c.plain.strip() for c in row.cells] for row in table.body]
        assert rows == [["Age"], ["Mean", "60"], [""], ["Events"], [text, ""]]
        assert table.body[-1].cells[0].indent == 1 and table.body[-1].height is None


@pytest.mark.parametrize("wrong", [[7], [-1], ["a"], "a"])
def test_a_wrong_number_of_a_row_stops(wrong):
    with pytest.raises(tr.ReportError, match="empty_rows"):
        by_sex(empty=wrong)


def test_two_page_columns(made):
    data = {"sex": ["F", "F", "M"], "site": ["1", "2", "1"], "n": ["4", "", "5"]}
    told = Told(pd.DataFrame(data), pages=["sex", "site"], empty_rows=[1])
    report = tr.Report(told).no_data(WORDS, valign="middle")
    assert labels(report) == ["sex: F, site: 1", "sex: F, site: 2", "sex: M, site: 1"]
    lines = pdf_lines(made(report, "pdf"))
    assert [page.count(WORDS) for page in lines] == [0, 1, 0]


@pytest.mark.parametrize("kind", ["pdf", "docx", "rtf"])
def test_a_wide_table_without_its_headings_says_it_once(made, kind):
    wide = pd.DataFrame({f"{i} {'x' * 30}": [] for i in range(8)})
    report = tr.Report(wide).no_data(WORDS)
    assert len(pages(report)) > 1
    assert len(pages(report.no_data(column_headings=False))) == 1


def test_values_are_those_of_the_printed_page():
    report = by_sex().no_data(WORDS, column_headings=False)
    assert report.frame.iloc[:, 0].tolist() == [
        "sex: F",
        "Rash",
        "Itch",
        "sex: M",
        WORDS,
    ]
    assert nobody().frame.empty and list(nobody().frame) == ["", "placebo", "drug"]


# ---- the middle of the page ---------------------------------------------------


@pytest.mark.parametrize("size", ["letter", "a4"])
@pytest.mark.parametrize("orientation", ["landscape", "portrait"])
@pytest.mark.parametrize("notes", [0, 1, 9])
@pytest.mark.parametrize("edges", [False, True])
@pytest.mark.parametrize("headings", [True, False])
def test_the_middle_of_the_free_room(made, size, orientation, notes, edges, headings):
    report = nobody(valign="middle", column_headings=headings)
    report = report.page(size=size, orientation=orientation)
    if notes:
        report = report.add_footnote(*(f"Note {i}." for i in range(notes)))
    if edges:
        report = report.page_header(left="Protocol", right="Page {page} of {pages}")
        report = report.page_footer(left="Program")
    ((lines, rules),) = seen(made(report, "pdf"))
    top, bottom = place(lines, WORDS)
    left, right = next((one["x0"], one["x1"]) for one in lines if one["text"] == WORDS)
    wide = {"letter": (792, 612), "a4": (841.9, 595.3)}[size]
    wide = wide[orientation == "portrait"]
    assert (left + right) / 2 == pytest.approx(wide / 2, abs=0.5)
    height = PAPER[size, orientation]
    # The line of a footer or note is 1.13 times its letters high, as in Word.
    end = height - 72 - (10.2 if edges else 0) - 10.2 * notes
    end -= 0 if headings or not notes else 10.2  # An empty line, where no line is.
    if headings:
        _, below, closing = rules
        assert closing == pytest.approx(end, abs=2)
        assert middle((top, bottom)) == pytest.approx((below + closing) / 2, abs=2)
    else:
        assert rules == []
        # An empty line stands below the title.
        start = place(lines, "Events")[1] + 11
        assert middle((top, bottom)) == pytest.approx((start + end) / 2, abs=2)
    if notes:
        assert place(lines, "Note 0")[0] > end - 3


def rows_high(raw, kind):
    """The least height of each row that says one, in points."""
    if kind == "docx":
        xml = docx_parts(raw)["word/document.xml"]
        found = re.findall(r'<w:trHeight w:val="(\d+)" w:hRule="atLeast"/>', xml)
    else:
        found = re.findall(rb"\\trrh(\d+)", raw)
    return [int(one) / 20 for one in found]


@pytest.mark.parametrize("kind", ["docx", "rtf"])
@pytest.mark.parametrize("size", ["letter", "a4"])
@pytest.mark.parametrize("orientation", ["landscape", "portrait"])
@pytest.mark.parametrize("notes", [0, 1, 9])
@pytest.mark.parametrize("edges", [False, True])
def test_the_row_of_word_and_rtf_fills_the_page(
    made, kind, size, orientation, notes, edges
):
    report = nobody(valign="middle").page(size=size, orientation=orientation)
    if notes:
        report = report.add_footnote(*(f"Note {i}." for i in range(notes)))
    if edges:
        report = report.page_header(left="Protocol").page_footer(left="Program")
    ((_, (_, below, closing)),) = seen(made(report, "pdf"))
    (high,) = rows_high(made(report, kind), kind)
    # One line less, so that Word never starts a second page.
    assert closing - below - 14 < high < closing - below - 10
    raw = made(report, kind)
    middle_ = b"\\clvertalc" if kind == "rtf" else '<w:vAlign w:val="center"/>'
    assert middle_ in (raw if kind == "rtf" else docx_parts(raw)["word/document.xml"])
    assert rows_high(made(report.no_data(valign="top"), kind), kind) == []


@pytest.mark.parametrize("kind", ["xlsx", "html", "md"])
def test_files_without_a_page_have_the_words_below_the_headings(made, kind):
    top = nobody()
    low = top.no_data(valign="middle")
    if kind == "xlsx":
        heights = [
            [row.height for row in openpyxl.load_workbook(io.BytesIO(raw)).active
             .row_dimensions.values()]
            for raw in (made(top, kind), made(low, kind))
        ]  # fmt: skip
        assert heights[0] == heights[1]
    else:
        text = made(low, kind).decode().replace("vertical-align:middle;", "")
        assert "height:4" not in text
        if kind == "md":
            assert text == made(top, kind).decode()


def test_a_picture_is_as_high_as_its_text(made):
    top, low = (made(nobody(valign=v), "png") for v in ("top", "middle"))
    assert top[16:24] == low[16:24]


def test_the_lines_of_a_table_without_headings_go_too(made):
    report = nobody(column_headings=False).borders("around")
    ((lines, rules),) = seen(made(report, "pdf"))
    assert rules == [] and [one["text"] for one in lines][-1] == WORDS
    hidden = nobody().column_headings(visible=False)
    assert seen(made(hidden, "pdf"))[0][1] == []


def test_the_parts_of_one_page_have_the_words_below_their_headings(made, plot):
    page = tr.one_page([nobody(), [nobody(), plot]]).no_data(valign="middle")
    (lines,) = pdf_lines(made(page, "pdf"))
    assert sum(WORDS in line for line in lines) == 2
    assert rows_high(made(page, "docx"), "docx") == []
    bare = tr.one_page([nobody(), plot]).no_data(column_headings=False)
    assert not any("placebo" in line for line in pdf_lines(made(bare, "pdf"))[0])


# ---- the width of the words ---------------------------------------------------


@pytest.mark.parametrize("headings", [True, False])
@pytest.mark.parametrize("valign", ["top", "middle"])
def test_a_narrow_table_makes_room_for_the_words(made, headings, valign):
    small = tr.Report(pd.DataFrame({"a": [], "b": []})).add_footnote("Note.")
    report = small.no_data(valign=valign, column_headings=headings)
    assert "No data" in pdf_lines(made(report, "pdf"))[0]
    report = report.no_data(WORDS)
    with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
        wide = {round(line["width"]) for line in file.pages[0].lines}
    # 24 letters of 5.4 points, and 5.4 at each side.
    assert len(wide) == headings and all(140 <= one <= 142 for one in wide)
    for kind in ("docx", "rtf"):
        rows = {"docx": docx_rows, "rtf": rtf_rows}[kind](made(report, kind))
        assert any(WORDS in row for row in rows)
    # Longer words use the whole page, and break there.
    lines = pdf_lines(made(report.no_data(LONG), "pdf"))[0]
    assert len([one for one in lines if "subject" in one]) == 2


def test_the_width_that_the_user_chose_stays(made):
    small = tr.Report(pd.DataFrame({"a": [], "b": []})).page(width="10%")
    assert sum(table_of(small.no_data(LONG)).widths) <= 1.001


@pytest.mark.parametrize("kind", ["html", "xlsx"])
def test_a_screen_and_excel_make_room_for_the_words(made, kind):
    small = tr.Report(pd.DataFrame({"a": [], "b": []})).no_data(WORDS)
    if kind == "html":
        found = re.findall(
            r'<col style="width:([\d.]+)in">', made(small, kind).decode()
        )
        assert sum(map(float, found)) > 24 * 0.07
    else:
        sheet = openpyxl.load_workbook(io.BytesIO(made(small, kind))).active
        both = sheet.column_dimensions["A"]  # Equal columns stand there once.
        assert (both.min, both.max) == (1, 2) and both.width > 12
        assert sheet.row_dimensions[2].height == 12  # one line


# ---- the page count -----------------------------------------------------------


@pytest.mark.parametrize("notes", [0, 1, 8])
def test_no_page_is_added(made, notes):
    report = by_sex().title("Table 1", LONG).add_footnote(*[LONG] * notes or ["x"])
    for valign in ("top", "middle"):
        for headings in (True, False):
            done = report.no_data(LONG, valign=valign, column_headings=headings)
            assert len(pdf_lines(made(done, "pdf"))) == 2


def test_no_room_for_the_middle(made):
    """The words stand on the page, or the error of every table says what is wrong."""
    report = nobody(valign="middle").add_footnote(*["Note."] * 60)
    with pytest.raises(tr.ReportError, match="leave no room"):
        made(report, "pdf")
    assert made(report, "docx") and made(report, "rtf")


def test_a_great_tables_table_shows_the_words():
    gt = pytest.importorskip("great_tables")
    bare = nobody(column_headings=False)
    for report in (nobody(), bare, by_sex().no_data(WORDS, column_headings=False)):
        table = report.to_great_tables()
        assert isinstance(table, gt.GT) and WORDS in table.as_raw_html()


def test_markdown_without_headings(made):
    text = made(nobody(column_headings=False), "md").decode()
    words = f'<div align="center">{WORDS}</div>'
    assert text == f"\n# Table 1\n# Events\n\n{words}\n"
    # Each page is a table of its own there.
    both = by_sex().no_data(WORDS, column_headings=False)
    lines = made(both, "md").decode().splitlines()
    assert lines[-3:] == ["**sex: M**", "", words]
    both = by_sex().no_data(WORDS)
    lines = made(both, "md").decode().splitlines()
    assert lines[-1] == words and lines[-3].startswith("|")


def test_a_terminal(made):
    text = repr(nobody(column_headings=False))
    assert "─" not in text and WORDS in text and "placebo" not in text
    rules = [x for x in repr(nobody().no_data(LONG)).splitlines() if "─" in x]
    assert {len(x) for x in rules} == {len(LONG)}  # as wide as the words
    both = repr(by_sex().no_data(WORDS, column_headings=False))
    assert "sex: M" in both and WORDS in both


def test_a_long_table_on_the_screen_counts_the_page_without_data():
    rows = 150
    data = {"term": ["Rash"] * rows + [""], "n": ["1"] * rows + [""]}
    data["sex"] = ["M", *["F"] * rows][::-1]
    told = Told(pd.DataFrame(data), row_labels="term", pages="sex", empty_rows=[rows])
    report = tr.Report(told).no_data(WORDS, column_headings=False)
    page = report._repr_html_()
    assert "Row 151 of 151" in page
    assert "trp-cut{border-bottom:0.75pt solid #212529!important}" in page
    first = tr.Report([nobody(column_headings=False), report])
    assert "trp-cut{border-bottom:0.75pt" in first._repr_html_()


def test_quarto_has_no_page_to_fill(tmp_path, monkeypatch):
    """There the table stands in a text, and so do its words."""
    file = tmp_path / "info.json"
    file.write_text(json.dumps({"format": {"identifier": {"base-format": "docx"}}}))
    monkeypatch.setenv("QUARTO_EXECUTE_INFO", str(file))
    text = nobody(valign="middle")._repr_markdown_()
    assert WORDS in text and "<w:trHeight" not in text
