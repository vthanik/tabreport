"""Lines, colours, marks, page header and footer, listings, and the journal look."""

import io
import re

import pandas as pd
import pdfplumber
import pytest
from extra import EXTRA, base
from readers import docx_parts, pdf_lines, plain

import tabular_report as tr
from tabular_report._formats.pdf_layout import lay_out
from tabular_report._resolve import resolve

DATA = {
    "site": ["1", "1", "1", "2"],
    "arm": ["A", "A", "B", "B"],
    "id": ["x", "y", "z", "w"],
    "n": [1, 2, 3, 4],
}


def small():
    return tr.Report(pd.DataFrame(DATA))


def tables_of(report):
    return resolve(report._data, report._says)


def table_of(report):
    return tables_of(report)[0]


def words(row):
    return [c.plain.replace("\u00a0", "") for c in row.cells]


def lines_at(table, side):
    """For each row, which cells have a line on one side."""
    return [
        "".join("x" if getattr(c.look, f"border_{side}") else "." for c in row.cells)
        for row in (*table.header, *table.body)
    ]


# ---- lines of the table -----------------------------------------------------


def test_lines_you_do_not_name_stay():
    table = table_of(small().page(lines={"top": None, "bottom": "2pt double red"}))
    assert lines_at(table, "top") == ["...."] * 5
    assert lines_at(table, "bottom") == ["xxxx", "....", "....", "....", "xxxx"]
    line = table.body[-1].cells[0].look.border_bottom
    assert (line.style, line.width, line.color) == ("double", 2.0, "#FF0000")


def test_a_set_of_lines_replaces_all():
    table = table_of(small().page(lines={"rows": "1pt solid"}).page(lines="none"))
    for side in ("top", "bottom", "left", "right"):
        assert set("".join(lines_at(table, side))) == {"."}
    table = table_of(small().page(lines="none"))
    assert set("".join(lines_at(table, "top"))) == {"."}


def test_frame():
    table = table_of(small().page(lines="frame"))
    assert lines_at(table, "left") == ["x..."] * 5
    assert lines_at(table, "right") == ["...x"] * 5
    assert lines_at(table, "top") == ["xxxx", *["...."] * 4]
    assert lines_at(table, "bottom") == [*["...."] * 4, "xxxx"]


def test_a_grid_has_no_line_away_from_the_table():
    # The notes stand at the margin of the page, and the table in its middle.
    report = small().footnote("A note.").page(lines="grid")
    assert table_of(report).notes[0].look.border_top is None
    asked = report.page(lines={"footnote": "1pt"})
    assert table_of(asked).notes[0].look.border_top.width == 1


def test_a_style_wins_over_the_line_of_the_table():
    report = small().page(lines="grid")
    report = report.style(columns="n", border_left="none")
    report = report.style(columns="id", border="1pt solid red", border_top="none")
    table = table_of(report)
    assert [bool(c.look.border_left) for c in table.body[1].cells] == [1, 1, 1, 0]
    look = table.body[1].cells[2].look
    assert look.border_top is None
    assert look.border_bottom.color == look.border_left.color == "#FF0000"


def test_a_heading_row_in_a_grid_is_one_cell_and_an_empty_row_is_not():
    table = table_of(small().groups("site").page(lines="grid"))
    kinds = [(row.kind, len(row.cells)) for row in table.body]
    assert kinds == [
        ("group", 1),
        *[("body", 3)] * 3,
        ("blank", 3),
        ("group", 1),
        ("body", 3),
    ]


@pytest.mark.parametrize(
    "wrong",
    [
        {"lines": "dotted"},
        {"lines": {"middle": "1pt solid"}},
        {"lines": {"top": "1pt 2pt"}},
        {"lines": {"top": "solid dashed"}},
        {"lines": {"top": ""}},
        {"lines": {"top": 5}},
        {"lines": 5},
        {"spacing": {"top": 1}},
        {"spacing": {"title": -1}},
        {"spacing": {"title": (1, 2, 3)}},
        {"spacing": {"title": 1.5}},
        {"stripe": "no-colour"},
        {"stripe": ("red", "blue", "green")},
        {"decimal_mark": ";"},
        {"footnote_marks": "stars"},
        {"page_header": "Page 1"},
        {"page_header": {"middle": "x"}},
        {"page_header": {"left": 5}},
        {"page_header": {"left": "{author}"}},
    ],
)
def test_wrong_page_settings(wrong):
    with pytest.raises(tr.TabularReportError):
        small().page(**wrong)


# ---- colours ----------------------------------------------------------------


def backgrounds(report):
    return [row.cells[0].look.background for row in table_of(report).body]


def test_stripes_count_rows_of_data_only():
    # The rows: heading, x, y, z, empty, heading, w.
    fills = backgrounds(small().groups("site").page(stripe="#EEEEEE"))
    grey = "#EEEEEE"
    assert fills == [None, None, grey, None, grey, grey, grey]
    assert backgrounds(small().page(stripe=("red", "blue")))[:2] == [
        "#FF0000",
        "#0000FF",
    ]
    assert backgrounds(small().page(stripe="red").page(stripe="none")) == [None] * 4


def test_an_own_background_wins_over_a_stripe():
    report = small().page(stripe="#EEEEEE").style(rows={"id": "y"}, background="red")
    assert backgrounds(report) == [None, "#FF0000", None, "#EEEEEE"]


# ---- parts ------------------------------------------------------------------


def test_the_look_of_each_part():
    report = (
        small()
        .title("T")
        .footnote("N")
        .groups("site")
        .split_by("arm", label="Arm {arm}")
        .spanners({"Both": ["id", "n"]})
        .page(page_header={"left": "L"}, page_footer={"right": "R"})
    )
    parts = ("title", "footnote", "header", "group", "section")
    for part in (*parts, "page_header", "page_footer"):
        report = report.style(part=part, italic=True)
    report = report.style(spanner="Both", color="navy")
    table = table_of(report)
    assert table.titles[0].look.italic and table.titles[0].look.bold
    assert table.notes[0].look.italic
    assert table.page_header[0].look.italic and table.page_footer[0].look.italic
    for row in table.header:
        assert all(c.look.italic for c in row.cells if c.text)
    spanner = next(row for row in table.header if row.kind == "spanner")
    assert spanner.cells[-1].look.color == "#000080"
    assert table.body[0].cells[0].look.italic
    assert not table.body[1].cells[0].look.italic


def test_only_some_headers_and_headings():
    report = small().groups("site", "arm")
    report = report.style(part="header", columns="n", color="red")
    report = report.style(part="group", rows={"site": "2"}, color="blue")
    report = report.style(part="group", columns="arm", bold=False)
    table = table_of(report)
    assert [c.look.color for c in table.header[0].cells] == [None, "#FF0000"]
    got = [
        (row.cells[0].plain, row.cells[0].look.color, row.cells[0].look.bold)
        for row in table.body
        if row.kind == "group"
    ]
    assert got == [
        ("1", None, True),
        ("A", None, False),
        ("B", None, False),
        ("2", "#0000FF", True),
        ("B", "#0000FF", False),
    ]


def test_a_title_that_is_not_bold_says_so_in_word(made):
    raw = made(small().title("Thin").style(part="title", bold=False), "docx")
    text = docx_parts(raw)["word/document.xml"]
    assert re.search(r'<w:rPr><w:b w:val="0"/></w:rPr><w:t[^>]*>Thin<', text)


@pytest.mark.parametrize(
    "wrong",
    [
        {"part": "margin", "bold": True},
        {"part": "spanner", "bold": True},
        {"part": "title", "spanner": "Both", "bold": True},
        {"part": "title", "rows": {"id": "x"}, "bold": True},
        {"part": "title", "columns": "id", "bold": True},
        {"part": "table", "bold": True},
        {"part": "title", "width": 2},
        {"part": "title", "font_size": 0},
        {"part": "title", "border_left": "1pt solid"},
        {"part": "header", "align": "decimal"},
        {"columns": "id", "valign": "center"},
        {"columns": "id", "font_size": -1},
        {"columns": "id", "border": "thick"},
        {"part": "header", "columns": "nope", "bold": True},
    ],
)
def test_wrong_places_and_settings(wrong):
    with pytest.raises(ValueError):
        small().style(**wrong)


def test_a_part_that_is_not_there():
    with pytest.raises(ValueError, match="does not make group headings"):
        table_of(small().groups("site").style(part="group", columns="n", bold=True))
    with pytest.raises(ValueError, match="Nothing"):
        table_of(small().style(spanner="Nothing", bold=True))


# ---- marked notes -----------------------------------------------------------


def notes(report):
    return ["".join(p.text for p in line.text) for line in table_of(report).notes]


def test_marks_follow_the_reading_order():
    report = (
        small()
        .title("T")
        .groups("site")
        .footnote("cell", rows={"id": "y"}, columns="n")
        .footnote("group", rows={"site": "2"}, part="group")
        .footnote("label", columns="n")
        .footnote("title", part="title")
        .footnote("plain")
        .footnote("row", rows={"id": "x"})
    )
    assert notes(report) == [
        "plain",
        "a title",
        "b label",
        "c row",
        "d cell",
        "e group",
    ]
    table = table_of(report)
    assert words(table.header[0]) == ["arm", "id", "nb"]
    assert [words(row) for row in table.body if "d" in "".join(words(row))] == [
        ["A", "y", "2d"]
    ]


def test_the_same_note_has_one_mark():
    report = small().footnote("same", columns=["id", "n"])
    report = report.footnote("same", rows={"id": "x"}, columns="arm")
    assert notes(report) == ["a same"]
    table = table_of(report)
    assert words(table.header[0]) == ["site", "arm", "ida", "na"]
    assert words(table.body[0])[1] == "Aa"


@pytest.mark.parametrize(
    ("kind", "raised"),
    [
        ("rtf", r"{\super a\nosupersub} A note."),
        ("html", '<sup style="font-size:65%;line-height:0">a</sup> A note.'),
        ("md", "^a^ A note."),
    ],
)
def test_the_mark_of_a_note_is_raised(made, kind, raised):
    text = made(small().footnote("A note.", columns="n"), kind).decode()
    assert raised in text
    # As beside the label that it marks.
    assert text.count(raised.removesuffix(" A note.")) == 2


def test_the_mark_of_a_note_is_raised_in_word_and_pdf(made):
    report = small().footnote("A note.", columns="n")
    parts = docx_parts(made(report, "docx"))
    mark = r'<w:vertAlign w:val="superscript"/></w:rPr><w:t [^>]*>a</w:t>'
    assert len(re.findall(mark, parts["word/document.xml"])) == 1
    assert len(re.findall(mark, parts["word/footer1.xml"])) == 1
    with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
        chars = file.pages[0].chars
    at = next(
        i
        for i, c in enumerate(chars)
        if c["text"] == "A" and i and chars[i + 2]["text"] == "n"
    )
    mark = next(c for c in reversed(chars[:at]) if c["text"] == "a")
    assert mark["size"] < chars[at]["size"] and mark["bottom"] < chars[at]["bottom"]


@pytest.mark.parametrize(
    ("kind", "want"),
    [
        ("letters", ["a", "b", "z", "aa"]),
        ("numbers", ["1", "2", "26", "27"]),
        ("symbols", ["*", "\u2020", "\u2020" * 5, "\u2021" * 5]),
    ],
)
@pytest.mark.filterwarnings("ignore:The table is wider")
def test_kinds_of_marks(kind, want):
    report = small().page(footnote_marks=kind)
    for i in range(27):
        report = report.footnote(f"note {i}", columns="n")
    got = [text.split(" ")[0] for text in notes(report)]
    assert [got[0], got[1], got[25], got[26]] == want
    assert len(set(got)) == 27


def test_marks_on_spanners_and_sections():
    report = (
        small()
        .spanners({"Both": ["id", "n"]})
        .split_by("arm", label="Arm {arm}")
        .footnote("over", spanner="Both")
        .footnote("part", rows={"arm": "B"}, part="section")
    )
    first, second = tables_of(report)
    heads = [
        [row.cells[0].plain for row in t.header if row.kind == "section"]
        for t in (first, second)
    ]
    assert heads == [["Arm A"], ["Arm Bb"]]
    assert "Botha" in [c.plain for row in first.header for c in row.cells]
    assert notes(report) == ["a over", "b part"]


def test_a_note_that_marks_nothing():
    with pytest.warns(tr.TabularReportWarning):
        report = small().footnote("lost", rows={"id": "nope"}, columns="n")
        assert notes(report) == []


@pytest.mark.parametrize(
    "wrong",
    [
        {"part": "footnote"},
        {"part": "body"},
        {"spanner": "Both", "part": "header"},
        {"columns": "nope"},
        {"part": "title", "columns": "n"},
    ],
)
def test_wrong_places_for_a_note(wrong):
    with pytest.raises(ValueError, match=r"footnote\(\)"):
        small().footnote("x", **wrong)


# ---- page header and footer -------------------------------------------------


def test_page_numbers_of_a_pdf_count_all_tables(made):
    report = (
        small()
        .split_by("arm", label="Arm {arm}")
        .page(
            page_header={"left": "Left", "right": "Page {page} of {npages}"},
            page_footer={"center": "{page}/{npages}"},
        )
    )
    pages = pdf_lines(made(report, "pdf"))
    assert [page[0] for page in pages] == ["Left Page 1 of 2", "Left Page 2 of 2"]
    assert [page[-1] for page in pages] == ["1/2", "2/2"]


def test_a_tall_page_header_moves_the_table_down(made):
    report = small().title("Title").page(page_header={"left": ["line"] * 12})
    raw = made(report, "pdf")
    with pdfplumber.open(io.BytesIO(raw)) as file:
        found = file.pages[0].extract_words()
    lines = [w for w in found if w["text"] == "line"]
    title = next(w for w in found if w["text"] == "Title")
    assert len(lines) == 12
    assert min(w["top"] for w in lines) >= 18
    assert title["top"] > max(w["bottom"] for w in lines)
    layout = lay_out(table_of(report))
    assert layout.top > 72
    assert lay_out(table_of(small())).top == 72


def test_a_page_footer_takes_room_from_the_rows(made):
    data = pd.DataFrame({"x": [f"row{i}" for i in range(200)]})
    plain_one = tr.Report(data).footnote("Note")
    report = plain_one.page(page_footer={"left": ["f"] * 5})
    counts = [len(lay_out(table_of(r)).pages[0]) for r in (plain_one, report)]
    assert counts[0] - counts[1] in (4, 5)
    pages = pdf_lines(made(report, "pdf"))
    assert all(page[-6:] == ["Note", *["f"] * 5] for page in pages)
    rows = [line for page in pages for line in page if line.startswith("row")]
    assert rows == list(data["x"])


def test_a_page_header_changes_side_by_side():
    report = small().page(page_header={"left": "a", "right": ["b", "c"]})
    report = report.page(page_header={"left": None, "center": "d"})
    bands = table_of(report).page_header
    got = [[(side, text[0].text) for side, text in band.slots] for band in bands]
    assert got == [[("center", "d"), ("right", "b")], [("right", "c")]]
    assert table_of(report.page(page_header={})).page_header == ()


def test_what_a_page_header_knows(monkeypatch):
    import __main__

    monkeypatch.setattr(__main__, "__file__", "/work/t_ae.py", raising=False)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")
    text = "{program}|{program_path}|{datetime}|{{x}}"
    band = table_of(small().page(page_header={"left": text})).page_header[0]
    got = "".join(p.text for p in band.left).split("|")
    assert got[0] == "t_ae.py"
    assert got[1].endswith("/work/t_ae.py")
    assert got[2:] == ["01JAN2026 00:00:00", "{x}"]


# ---- lines on the pages of a PDF --------------------------------------------


def test_a_grid_is_closed_on_every_page():
    data = pd.DataFrame({"x": range(100), "y": range(100)})
    layout = lay_out(table_of(tr.Report(data).page(lines="grid")))
    assert len(layout.pages) > 1
    for page in layout.pages:
        assert all(box.look.border_bottom for box in page[-1].boxes)


def test_a_table_that_goes_on_says_so_without_an_empty_line(made):
    data = pd.DataFrame({"x": ["a long text"] * 100})
    report = tr.Report(data).title("T").page(continuation="(continued)")
    report = report.page(spacing={"title": 0, "body": 0})
    first, second, *_ = pdf_lines(made(report, "pdf"))
    assert first[:2] == ["T", "x"]
    assert second[:3] == ["T", "(continued)", "x"]


def test_the_line_of_the_notes_is_as_wide_as_the_table(made):
    report = EXTRA["foot"]()
    with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
        page = file.pages[0]
        widths = {round(line["x1"] - line["x0"], 1) for line in page.lines}
        note = next(w for w in page.extract_words() if w["text"] == "Note")
        lowest = max(line["top"] for line in page.lines)
    assert widths == {round(table_of(report).edges[-1] / 20, 1)}
    assert 0 < note["top"] - lowest < 10


def test_spaces_that_line_numbers_up_are_not_underlined():
    report = base().style(rows={"stat_label": "ASIAN"}, underline=True)
    row = next(r for r in table_of(report).body if r.cells[0].plain == "ASIAN")
    cell = row.cells[1]
    assert cell.plain.startswith("\u00a0")
    assert cell.look.underline is None
    drawn = [p.text for p in cell.text if p.look and p.look.underline]
    assert drawn == [cell.plain.strip("\u00a0")]


# ---- listings and empty tables ----------------------------------------------


def test_a_listing_prints_a_value_once_in_each_outer_group():
    report = small().groups("site", "arm", display="column")
    got = [words(row)[:2] for row in table_of(report).body]
    assert got == [["1", "A"], ["", ""], ["", "B"], ["2", "B"]]


def test_blank_lines_of_a_listing():
    report = small().groups("site", display="column", blank_line=True)
    kinds = [row.kind for row in table_of(report).body]
    assert kinds == ["body", "body", "body", "blank", "body"]


def test_repeat_prints_the_value_in_every_row():
    report = small().groups("site", "arm", display="repeat")
    got = [words(row)[:2] for row in table_of(report).body]
    assert got == [["1", "A"], ["1", "A"], ["1", "B"], ["2", "B"]]


@pytest.mark.parametrize("display", ["column", "repeat", "row"])
def test_a_blank_line_only_between_the_groups_of_one_column(display):
    def blanks(blank_line):
        report = small().groups("site", "arm", display=display, blank_line=blank_line)
        kinds = [row.kind for row in table_of(report).body if row.kind != "group"]
        return [i for i, kind in enumerate(kinds) if kind == "blank"]

    assert blanks("site") == [3]
    assert blanks(["arm"]) == blanks(True) == [2, 4]
    assert blanks([]) == blanks(False) == []


def test_a_column_that_is_not_shown_only_makes_blank_lines():
    shown = small().groups("site", display="column", blank_line=True)
    kinds = [row.kind for row in table_of(shown).body]
    hidden = tr.Report(pd.DataFrame(DATA), columns=["n"]).groups(
        "site", display="column", blank_line=True
    )
    assert [row.kind for row in table_of(hidden).body] == kinds
    assert "blank" in kinds


def test_the_name_of_a_blank_line_must_be_a_group():
    with pytest.raises(ValueError, match="blank_line='n' is not one of the groups"):
        small().groups("site", blank_line="n")


@pytest.mark.parametrize("lines", ["default", "grid"])
def test_no_rows(lines, made):
    report = tr.Report(pd.DataFrame(DATA).iloc[:0]).title("T")
    report = report.page(empty_text="Nobody.", lines=lines).groups("site")
    (row,) = table_of(report).body
    assert [(c.plain, c.columns) for c in row.cells] == [("Nobody.", 3)]
    assert row.cells[0].look.border_bottom
    assert pdf_lines(made(report, "pdf"))[0] == ["T", "arm id n", "Nobody."]


def test_full_width():
    table = table_of(small().page(full_width=True))
    assert sum(table.widths) == pytest.approx(9.0, abs=0.01)
    fixed = small().page(full_width=True).style(columns="id", width=1.0)
    assert table_of(fixed).widths[2] == 1.0


# ---- the journal look -------------------------------------------------------


def journal():
    demo = tr.data.demographics()
    return (
        tr.Report(demo, columns={"stat_label": "Characteristic", "placebo": "Placebo"})
        .page(stripe="#EEEEEE", page_header={"right": "Page {page}"}, lines="grid")
        .pipe(tr.journal)
        .title("Table 1. Baseline characteristics")
        .show_n({"placebo": 86})
        .groups("variable")
        .footnote("SD, standard deviation.")
    )


def test_a_journal_table_follows_the_rules_of_journals(made):
    table = table_of(journal())
    assert table.page.orientation == "portrait"
    assert table.page.font == "Times New Roman"
    assert not table.page_header and not table.page_footer
    cells = [c for row in (*table.header, *table.body) for c in row.cells]
    looks = [c.look for c in cells] + [t.look for t in (*table.titles, *table.notes)]
    for look in looks:
        assert look.border_left is look.border_right is look.background is None
        assert look.color is None
        for line in (look.border_top, look.border_bottom):
            assert line is None or line.color == "#000000"
    # Centred by the cell: no spaces that push the numbers.
    numbers = [row.cells[1] for row in table.body if row.kind == "body"]
    assert all(c.look.align == "center" for c in numbers)
    data = tr.data.demographics()
    assert [c.plain for c in numbers] == list(data["placebo"])
    assert table.titles[0].look.align == "left"
    for kind in ("rtf", "docx", "pdf"):
        assert made(journal(), kind)


def test_the_second_title_line_of_a_journal_table_is_a_subtitle():
    data = tr.data.demographics()

    def bold(report):
        return [line.look.bold for line in table_of(report).titles]

    look = tr.Report(data).pipe(tr.journal)  # also before there is a title
    assert bold(look) == []
    assert bold(look.title("Table 1")) == [True]
    assert bold(look.title("Table 1", "By treatment", "In 2025")) == [
        True,
        False,
        False,
    ]
    again = look.title("Table 1", "By treatment").style(part="title", bold=True)
    assert bold(again) == [True, True]
    with pytest.raises(tr.TabularReportError, match="title has no line 3"):
        table_of(tr.Report(data).title("A", "B").style(part="title", rows=3, bold=True))


def test_a_step_after_the_journal_look_changes_it():
    report = journal().page(orientation="landscape")
    report = report.style(columns="placebo", align="decimal")
    table = table_of(report)
    assert table.page.orientation == "landscape"
    assert any("\u00a0" in row.cells[-1].plain for row in table.body)


def test_words_of_every_extra_table_are_in_the_pdf(made):
    demo = tr.data.demographics()
    for name in ("grid", "stripe", "parts", "marks"):
        (page,) = pdf_lines(made(EXTRA[name](), "pdf"))
        text = plain("".join(page))
        for column in ("stat_label", "placebo", "Total"):
            for value in demo[column]:
                assert plain(str(value)) in text


def test_the_rule_under_a_spanner_meets_the_lines_of_a_grid():
    report = small().spanners({"Both": ["id", "n"]})
    plain, grid = (
        [band.inset for band in lay_out(table_of(r)).head]
        for r in (report, report.page(lines="grid"))
    )
    assert any(plain)
    assert not any(grid)


def test_two_parts_that_ask_for_lines_share_them():
    report = small().title("T").footnote("N")
    gaps = table_of(report.page(spacing={"title": (0, 1), "body": (3, 2)})).gaps
    assert (gaps.title_above, gaps.title_below, gaps.notes_above) == (0, 3, 2)


def test_a_group_that_is_not_shown_does_not_print_the_names_again():
    rows = {
        "test": ["ALT", "ALT", "AST"],
        "visit": ["Week 2", "Week 4", "Week 2"],
        "part": [1, 2, 3],
    }
    names = {"test": "Test", "visit": "Visit"}
    report = tr.Report(pd.DataFrame(rows), columns=names)
    report = report.groups("part", "test", display="column", blank_line="part")
    assert report._repr_html_().count("ALT") == 1


# ---- an empty line below the column labels ----------------------------------


@pytest.mark.parametrize("lines", ["default", "grid"])
def test_an_empty_line_below_the_column_labels(lines, made):
    report = small().page(spacing={"header": (0, 2)}, lines=lines)
    table = table_of(report)
    assert [row.kind for row in table.header] == ["body", "blank", "blank"]
    assert [row.kind for row in table.body] == ["body"] * 4
    # The line below the labels stays below the labels.
    assert lines_at(table, "bottom")[:2] == [
        "xxxx",
        "...." if lines == "grid" else ".",
    ]
    assert lines_at(table, "left")[1] == ("xxxx" if lines == "grid" else ".")
    word = docx_parts(made(report, "docx"))["word/document.xml"]
    assert word.count("<w:tblHeader/>") == 3
    # As high as an empty row between two groups, which holds a space.
    rows = re.findall(r"<w:tr>.*?</w:tr>", word)
    assert "<w:t " in rows[1] and "<w:t " in rows[2]
    assert made(report, "rtf").count(b"\\trhdr") == 3
    page = made(report, "html").decode()
    head = page[page.index("<thead") : page.index("</thead>")]
    assert head.count("<tr") == 3 and head.count("<th ") == 4
    empty = r"\| &nbsp; \| &nbsp; \| &nbsp; \| &nbsp; \|"
    assert len(re.findall(empty, made(report, "md").decode())) == 2
    # The values for checking, and the text of a terminal, are as before.
    assert report.frame.equals(small().frame)
    assert repr(report) == repr(small())


def test_the_line_below_the_labels_is_on_every_page(made):
    data = pd.DataFrame({"a": [f"r{i}" for i in range(90)]})

    def first_row(report):
        """How far the first row stands below the label, on each page."""
        with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
            out = []
            for page in file.pages:
                words = page.extract_words()
                out.append(words[1]["top"] - words[0]["top"])
            return out

    plain, wide = (
        first_row(tr.Report(data, columns={"a": "Label"}).page(font_size=10, **more))
        for more in ({}, {"spacing": {"header": (0, 1)}})
    )
    assert len(wide) >= 3
    assert [round(w - plain[0]) for w in wide] == [13] * len(wide)


def test_the_labels_share_the_line_above_with_the_title():
    report = small().title("T").split_by("site")
    gaps = table_of(report.page(spacing={"header": (3, 0)})).gaps
    assert (gaps.title_below, gaps.section_below) == (3, 3)


# ---- parts without a heading ------------------------------------------------


@pytest.mark.parametrize(
    ("part", "display"), [(["", "", " ", " "], "row"), ([1, 1, 2, 2], "column")]
)
def test_an_empty_line_stands_between_parts_without_a_heading(part, display, made):
    data = pd.DataFrame({"part": part, "row": list("abcd"), "n": [1, 2, 3, 4]})
    report = tr.Report(data, columns=["row", "n"])
    report = report.groups("part", display=display, blank_line=True)
    kinds = ["body", "body", "blank", "body", "body"]
    assert [row.kind for row in table_of(report).body] == kinds
    assert made(report, "md").decode().count("| &nbsp; | &nbsp; |") == 1
