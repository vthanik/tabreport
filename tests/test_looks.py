"""Lines, colours, marks, page header and footer, sections in a column, the themes."""

import io
import re
from itertools import pairwise

import pandas as pd
import pdfplumber
import pytest
from extra import EXTRA
from readers import docx_parts, pdf_lines, plain
from seen import Told, notes, pages, table_of, titles
from tables import demo

import tabreport as tr
from tabreport._formats.pdf_layout import lay_out

DATA = {
    "site": ["1", "1", "1", "2"],
    "arm": ["A", "A", "B", "B"],
    "id": ["x", "y", "z", "w"],
    "n": [1, 2, 3, 4],
}


def small(**words):
    return tr.Report(pd.DataFrame(DATA), **words)


def words(row):
    return [c.plain.replace("\u00a0", "") for c in row.cells]


def lines_at(table, side):
    """For each row, which cells have a line on one side."""
    return [
        "".join("x" if getattr(c.look, f"border_{side}") else "." for c in row.cells)
        for row in (*table.header, *table.body)
    ]


def kinds(report):
    return [row.kind for row in table_of(report).body]


# ---- lines of the table -----------------------------------------------------


def test_three_lines_without_a_step():
    for report in (small(), small().theme("journal")):
        table = table_of(report)
        assert lines_at(table, "top") == ["xxxx", *["...."] * 4]
        assert lines_at(table, "bottom") == ["xxxx", *["...."] * 3, "xxxx"]
        assert set("".join(lines_at(table, "left"))) == {"."}


def test_lines_you_do_not_name_stay():
    report = small().borders("above column headers", visible=False)
    report = report.borders("below table", linestyle="double", linewidth=2, color="red")
    table = table_of(report)
    assert lines_at(table, "top") == ["...."] * 5
    assert lines_at(table, "bottom") == ["xxxx", "....", "....", "....", "xxxx"]
    line = table.body[-1].cells[0].look.border_bottom
    assert (line.style, line.width, line.color) == ("double", 2.0, "#FF0000")


def test_a_second_call_changes_only_what_it_names():
    report = small().borders("below table", linewidth=2, color="red")
    line = table_of(report.borders("below table", linestyle="dotted")).body[-1]
    border = line.cells[0].look.border_bottom
    assert (border.style, border.width, border.color) == ("dotted", 2.0, "#FF0000")


def test_without_a_place_all_lines_that_there_are():
    table = table_of(small().borders("between rows").borders(visible=False))
    for side in ("top", "bottom", "left", "right"):
        assert set("".join(lines_at(table, side))) == {"."}
    thick = table_of(small().borders(linewidth=2))
    assert thick.header[0].cells[0].look.border_top.width == 2
    assert lines_at(thick, "bottom") == lines_at(table_of(small()), "bottom")


def test_a_line_around_the_table():
    table = table_of(small().borders("around"))
    assert lines_at(table, "left") == ["x..."] * 5
    assert lines_at(table, "right") == ["...x"] * 5
    assert lines_at(table, "top") == ["xxxx", *["...."] * 4]
    assert lines_at(table, "bottom")[-1] == "xxxx"


def test_a_grid_has_no_line_away_from_the_table():
    # The notes stand at the margin of the page, and the table in its middle.
    report = small().add_footnote("A note.").borders("all")
    assert table_of(report).notes[0].look.border_top is None
    asked = report.borders("above footnotes", linewidth=1)
    assert table_of(asked).notes[0].look.border_top.width == 1


def test_lines_of_some_cells_win_over_those_of_the_table():
    report = small().borders("all").borders("left", columns="n", visible=False)
    report = report.borders("around", columns="id", color="red")
    report = report.borders("above", columns="id", rows={"id": "y"}, visible=False)
    table = table_of(report)
    assert [bool(c.look.border_left) for c in table.body[1].cells] == [1, 1, 1, 0]
    look = table.body[1].cells[2].look
    assert look.border_top is None
    assert look.border_left.color == look.border_right.color == "#FF0000"


def test_a_line_below_a_row():
    table = table_of(small().borders("below", rows={"id": "y"}, linestyle="dotted"))
    assert lines_at(table, "bottom")[2] == "xxxx"
    assert table.body[1].cells[0].look.border_bottom.style == "dotted"


def test_a_line_around_a_column_ends_at_the_table():
    table = table_of(small().borders("around", columns="n", color="red"))
    assert lines_at(table, "left")[1:] == ["...x"] * 4
    tops = [row.cells[3].look.border_top for row in table.body]
    assert [bool(one) for one in tops] == [True, False, False, False]


def test_a_section_in_a_grid_is_one_cell_and_an_empty_row_is_not():
    table = table_of(small(row_groups="site").borders("all"))
    assert [(row.kind, len(row.cells)) for row in table.body] == [
        ("group", 1),
        *[("body", 3)] * 3,
        ("blank", 3),
        ("group", 1),
        ("body", 3),
    ]


@pytest.mark.parametrize(
    ("where", "said", "message"),
    [
        (["middle"], {}, "there is no line 'middle'"),
        (["below column headers"], {"rows": "x"}, "is a line of the whole table"),
        (["above"], {}, r"'above' of what\? Add rows= or columns="),
        ([], {"rows": "x"}, "name the side too"),
        (["left"], {"linestyle": "thin"}, "linestyle='thin'"),
        (["left"], {"linewidth": 0}, "write visible=False"),
        (["left"], {"color": "no-colour"}, "no-colour"),
        ([], {}, "says nothing"),
        (["left"], {"lw": 1}, "linewidth="),
    ],
)
def test_wrong_lines(where, said, message):
    with pytest.raises(tr.ReportError, match=message):
        small().borders(*where, **said)


# ---- parts ------------------------------------------------------------------


def test_the_look_of_each_part():
    slanted = {"italic": True, "color": "navy", "fontsize": 7}
    report = (
        small(row_groups="site", pages="arm")
        .title("T", **slanted)
        .add_footnote("N", **slanted)
        .column_headers({"Both": {"id": "id", "n": "n"}}, **slanted)
        .row_groups(**slanted)
        .page_header(left="L", **slanted)
        .page_footer(right="R", **slanted)
    )
    table = table_of(report)
    heads = [c.look for row in table.header for c in row.cells if row.kind != "section"]
    found = [table.titles[0].look, table.notes[0].look, *heads]
    found += [table.page_header[0].look, table.page_footer[0].look]
    found += [table.body[0].cells[0].look]
    for look in found:
        assert (look.italic, look.color, look.size) == (True, "#000080", 7)
    assert table.titles[0].look.bold
    assert not table.body[1].cells[0].look.italic


def test_the_look_of_one_label():
    over = {"site": "s", "arm": "a", "Both": {"id": "id", "n": "Number"}}
    report = small().column_headers(over)
    top, low = table_of(report.column_headers(columns="Both", color="blue")).header
    assert [c.look.color for c in top.cells] == [None, "#0000FF"]
    assert {c.look.color for c in low.cells} == {None}
    for name in ("n", "Number"):
        _, low = table_of(report.column_headers(columns=name, color="red")).header
        assert [c.look.color for c in low.cells] == [None, None, None, "#FF0000"]


def test_the_look_of_one_section():
    report = small(row_groups=["site", "arm"])
    report = report.row_groups("2", color="blue")
    report = report.row_groups("arm", bold=False)
    got = [
        (row.cells[0].plain.strip(), row.cells[0].look.color, row.cells[0].look.bold)
        for row in table_of(report).body
        if row.kind == "group"
    ]
    assert got == [
        ("1", None, True),
        ("A", None, False),
        ("B", None, False),
        ("2", "#0000FF", True),
        ("B", None, False),
    ]


def test_a_title_that_is_not_bold_says_so_in_word(made):
    raw = made(small().title("Thin", bold=False), "docx")
    text = docx_parts(raw)["word/document.xml"]
    assert re.search(r'<w:rPr><w:b w:val="0"/></w:rPr><w:t[^>]*>Thin<', text)


def test_each_part_can_be_hidden_and_shown_again():
    report = small(row_groups="site").title("T").add_footnote("N")
    report = report.page_header(left="L").page_footer(left="F")
    for step in ("title", "add_footnote", "page_header", "page_footer"):
        parts = {
            "title": lambda t: t.titles,
            "add_footnote": lambda t: t.notes,
            "page_header": lambda t: t.page_header,
            "page_footer": lambda t: t.page_footer,
        }
        gone = getattr(report, step)(visible=False)
        assert parts[step](table_of(gone)) == ()
        assert parts[step](table_of(getattr(gone, step)(visible=True)))
    assert table_of(report.column_headers(visible=False)).header == ()
    assert "group" not in kinds(report.row_groups(visible=False))
    # The empty lines stay.
    assert "blank" in kinds(report.row_groups(visible=False))


# ---- marked notes -----------------------------------------------------------


def test_marks_follow_the_reading_order():
    report = (
        small(row_groups="site")
        .title("T")
        .column_headers({"arm": "arm", "Both": {"id": "id", "n": "n"}})
        .add_footnote("cell", rows={"id": "y"}, columns="n")
        .add_footnote("section", rows={"site": "2"})
        .add_footnote("label", columns="n")
        .add_footnote("over", columns="Both")
        .add_footnote("plain")
        .add_footnote("row", rows={"id": "x"})
    )
    assert notes(report) == [
        "plain",
        "a over",
        "b label",
        "c row",
        "d cell",
        "e section",
    ]
    table = table_of(report)
    assert words(table.header[0]) == ["", "Botha"]
    assert words(table.header[1]) == ["arm", "id", "nb"]
    assert [words(row) for row in table.body if "d" in "".join(words(row))] == [
        ["A", "y", "2d"]
    ]
    assert [words(row) for row in table.body if row.kind == "group"][-1] == ["2e"]


def test_a_row_and_a_section_by_their_printed_text():
    data = pd.DataFrame(
        {"soc": ["Skin", "Skin"], "term": ["Rash", "Itch"], "drug": ["1", "2"]}
    )
    report = tr.Report(data, row_labels="term", row_groups="soc")
    report = report.add_footnote("One.", rows="Itch").add_footnote("Two.", rows="Skin")
    assert notes(report) == ["a Two.", "b One."]
    assert [words(row)[0] for row in table_of(report).body] == [
        "Skina",
        "Rash",
        "Itchb",
    ]


def test_the_same_note_has_one_mark():
    report = small().add_footnote("same", columns=["id", "n"])
    report = report.add_footnote("same", rows={"id": "x"}, columns="arm")
    assert notes(report) == ["a same"]
    table = table_of(report)
    assert words(table.header[0]) == ["site", "arm", "ida", "na"]
    assert words(table.body[0])[1] == "Aa"


def test_short_forms_stand_in_one_line_below_the_other_notes():
    report = small().add_footnote({"SD": "standard deviation"})
    report = report.add_footnote("Mine.", columns="n").add_footnote("Safety.")
    assert notes(report)[-1] == "Abbreviation: SD, standard deviation."
    more = report.add_footnote({"CI": "confidence interval", "ae": "adverse event"})
    assert notes(more) == [
        "Safety.",
        "a Mine.",
        "Abbreviations: ae, adverse event; CI, confidence interval; SD, standard "
        "deviation.",
    ]


@pytest.mark.parametrize(
    ("kind", "raised"),
    [
        ("rtf", r"{\super a\nosupersub} A note."),
        ("html", '<sup style="font-size:65%;line-height:0">a</sup> A note.'),
        ("md", "^a^ A note."),
    ],
)
def test_the_mark_of_a_note_is_raised(made, kind, raised):
    text = made(small().add_footnote("A note.", columns="n"), kind).decode()
    assert raised in text
    # As beside the label that it marks.
    assert text.count(raised.removesuffix(" A note.")) == 2


def test_the_mark_of_a_note_is_raised_in_word_and_pdf(made):
    report = small().add_footnote("A note.", columns="n")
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


@pytest.mark.filterwarnings("ignore:The table is wider")
def test_after_z_comes_aa():
    report = small()
    for i in range(27):
        report = report.add_footnote(f"note {i}", columns="n")
    got = [text.split(" ")[0] for text in notes(report)]
    assert [got[0], got[1], got[25], got[26]] == ["a", "b", "z", "aa"]


@pytest.mark.parametrize(
    ("said", "message"),
    [
        ({"columns": "nope"}, "no column or label 'nope'"),
        ({"rows": "nope"}, "no row 'nope'"),
        ({"rows": {"id": "nope"}}, "'nope'"),
        ({"rows": {"idd": "x"}}, "'idd'"),
    ],
)
def test_wrong_places_for_a_note(said, message):
    with pytest.raises(tr.ReportError, match=rf"add_footnote\(\).*{message}"):
        pages(small().add_footnote("x", **said))


def test_a_place_without_a_note():
    with pytest.raises(tr.ReportError, match="write the note too"):
        small().add_footnote(rows="x")
    with pytest.raises(tr.ReportError, match="have no mark"):
        pages(small().add_footnote({"SD": "standard deviation"}, columns="n"))


# ---- page header and footer -------------------------------------------------


def test_page_numbers_of_a_pdf_count_all_tables(made):
    report = small(pages="arm").page_header(left="Left", right="Page {page} of {pages}")
    found = pdf_lines(made(report.page_footer(center="{page}/{pages}"), "pdf"))
    assert [page[0] for page in found] == ["Left Page 1 of 2", "Left Page 2 of 2"]
    assert [page[-1] for page in found] == ["1/2", "2/2"]


def test_a_tall_page_header_moves_the_table_down(made):
    report = small().title("Title").page_header(left=["line"] * 12)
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
    alone = tr.Report(data).add_footnote("Note")
    report = alone.page_footer(left=["f"] * 5)
    counts = [len(lay_out(table_of(r)).pages[0]) for r in (alone, report)]
    assert counts[0] - counts[1] in (4, 5)
    found = pdf_lines(made(report, "pdf"))
    assert all(page[-6:] == ["Note", *["f"] * 5] for page in found)
    rows = [line for page in found for line in page if line.startswith("row")]
    assert rows == list(data["x"])


def test_a_page_header_changes_side_by_side():
    report = small().page_header(left="a", right=["b", "c"])
    report = report.page_header(left="", center="d")
    bands = table_of(report).page_header
    got = [
        [(side, "".join(p.text for p in text)) for side, text in band.slots]
        for band in bands
    ]
    assert got == [[("left", ""), ("center", "d"), ("right", "b")], [("right", "c")]]


def test_what_a_page_header_knows(monkeypatch):
    import __main__

    monkeypatch.setattr(__main__, "__file__", "/work/t_ae.py", raising=False)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")
    text = "{program}|{program_path}|{datetime}|{{x}}"
    band = table_of(small().page_header(left=text)).page_header[0]
    got = "".join(p.text for p in band.left).split("|")
    assert got[0] == "t_ae.py"
    assert got[1].endswith("/work/t_ae.py")
    assert got[2:] == ["01JAN2026 00:00:00", "{x}"]


@pytest.mark.parametrize("said", ["{author}", "{npages}", 5])
def test_wrong_words_in_a_page_header(said):
    with pytest.raises(tr.ReportError, match=r"page_header\(\)"):
        small().page_header(left=said)


# ---- lines on the pages of a PDF --------------------------------------------


def test_a_grid_is_closed_on_every_page():
    data = pd.DataFrame({"x": range(100), "y": range(100)})
    layout = lay_out(table_of(tr.Report(data).borders("all")))
    assert len(layout.pages) > 1
    for page in layout.pages:
        assert all(box.look.border_bottom for box in page[-1].boxes)


def test_the_rule_under_a_label_meets_the_lines_of_a_grid():
    report = small().column_headers({"site": "s", "arm": "a", "Both": ["id", "n"]})
    alone, grid = (
        [band.inset for band in lay_out(table_of(r)).head]
        for r in (report, report.borders("all"))
    )
    assert any(alone)
    assert not any(grid)


def test_spaces_that_line_numbers_up_are_not_underlined():
    report = demo().cells(rows={"stat_label": "ASIAN"}, underline=True)
    row = next(r for r in table_of(report).body if r.cells[0].plain == "ASIAN")
    cell = row.cells[1]
    assert cell.plain.startswith("\u00a0")
    assert cell.look.underline is None
    drawn = [p.text for p in cell.text if p.look and p.look.underline]
    assert drawn == [cell.plain.strip("\u00a0")]


def test_words_of_every_extra_table_are_in_the_pdf(made):
    demographics = tr.data.demographics()
    for one in EXTRA.values():
        (page,) = pdf_lines(made(one(), "pdf"))
        text = plain("".join(page))
        for column in ("stat_label", "placebo", "Total"):
            for value in demographics[column]:
                assert plain(str(value)) in text


# ---- sections in a column, empty lines and empty tables -----------------------


def test_a_section_in_a_column_prints_each_value_once():
    report = small(row_groups=["site", "arm"], row_labels="id", layout="tabular")
    got = [words(row)[:2] for row in table_of(report).body if row.kind == "body"]
    assert got == [["1", "A"], ["", ""], ["", "B"], ["2", "B"]]


def test_one_section_in_a_row_and_the_inner_one_in_a_column():
    said = {"row_groups": ["site", "arm"], "row_labels": "id"}
    report = small(**said, layout={"arm": "tabular"})
    got = [words(row)[:2] for row in table_of(report).body if row.kind != "blank"]
    assert got == [["1"], ["A", "x"], ["", "y"], ["B", "z"], ["2"], ["B", "w"]]
    with pytest.raises(
        tr.ReportError, match="'site' has a column of its own, so 'arm'"
    ):
        small(**said, layout={"site": "tabular"})
    with pytest.raises(tr.ReportError, match=r"'arms'.*not in row_groups.*'arm'"):
        small(**said, layout={"arms": "tabular"})
    assert pages(small(**said, layout="compact")) == pages(small(**said))


def test_the_label_of_a_section_column():
    report = small(row_groups="site", columns="n", layout="tabular")
    report = report.column_headers({"site": "Site", "n": "N"})
    assert words(table_of(report).header[0]) == ["Site", "N"]
    with pytest.raises(tr.ReportError, match=r"layout=\{'site': \"tabular\"\}"):
        pages(small(row_groups="site").column_headers({"site": "Site", "n": "N"}))


@pytest.mark.parametrize("layout", ["compact", "tabular"])
def test_where_empty_lines_stand(layout):
    def blanks(**said):
        report = small(row_groups=["site", "arm"], layout=layout)
        report = report.blank_lines(**said) if said else report
        found = [kind for kind in kinds(report) if kind != "group"]
        return [i for i, kind in enumerate(found) if kind == "blank"]

    # Between two sections, also of one row if its name has a line of its own.
    want = [2] if layout == "tabular" else [2, 4]
    assert blanks() == blanks(visible=True) == want
    assert blanks(after="site") == [3]
    assert blanks(after="arm") == [2, 4]
    assert blanks(visible=False) == []


def test_empty_lines_after_a_column_that_is_not_printed():
    report = small().column_headers({"n": "N"}).blank_lines(after="site")
    assert kinds(report) == ["body", "body", "body", "blank", "body"]
    with pytest.raises(tr.ReportError, match="'sit'"):
        pages(small().blank_lines(after="sit"))


def told(said, level=(0, 0, 1, 0, 0), **more):
    """An object that says above which of its rows an empty line stands."""
    data = {"term": list("ABCDE"), "level": list(level), "drug": list("12345")} | more
    use = {"row_groups": "part"} if "part" in more else {}
    words = {"row_labels": "term", "indent": "level", "empty_lines": said, **use}
    return tr.Report(Told(pd.DataFrame(data), **words))


def above(report):
    """The label of each row with an empty line above it."""
    body = table_of(report).body
    return [words(b)[0] for a, b in pairwise(body) if a.kind == "blank"]


def test_an_object_says_where_its_empty_lines_stand():
    assert above(told({})) == ["B", "D"]
    assert above(told({3: False, 4: True})) == ["B", "E"]
    # The line stays if the row below it is hidden, and is one line only.
    flat = [0] * 5
    hidden = told({2: True}, level=flat).cells(rows="C", visible=False)
    assert above(hidden) == ["D"]
    assert above(told({0: True}, level=[0] * 5)) == []
    # Two sections stay apart.
    parts = told({1: False}, level=[0] * 5, part=[1, 2, 2, 2, 2])
    assert kinds(parts)[:4] == ["group", "body", "blank", "group"]


def test_the_steps_of_the_user_win_over_the_empty_lines_of_an_object():
    report = told({3: False, 4: True})
    bare = tr.Theme().blank_lines(visible=False)
    assert above(report.blank_lines(visible=False)) == []
    assert above(report.theme("journal")) == above(report.theme(bare)) == []
    assert above(report.theme(bare).blank_lines(visible=True)) == ["B", "E"]
    assert above(report.blank_lines(after="level")) == ["C", "D"]


@pytest.mark.parametrize("said", [{9: True}, [1], {1: "yes"}])
def test_wrong_empty_lines_of_an_object(said):
    with pytest.raises(tr.ReportError, match="empty_lines"):
        pages(told(said))


LONG = "Reasons of the patients who left the study before the last visit"


def headed(label=LONG, drug="", **more):
    """A line without numbers above two rows, as an object says it."""
    data = {"term": [label, "Age", "Sex"], "level": [0, 1, 1], "drug": [drug, "1", "2"]}
    words = {"row_labels": "term", "indent": "level", "wide_rows": [0], **more}
    return tr.Report(Told(pd.DataFrame(data), **words))


def test_a_line_without_numbers_stands_over_the_columns():
    made, short = table_of(headed()), table_of(headed("Age"))
    assert made.widths == short.widths
    (only,) = made.body[0].cells
    assert (only.plain, only.columns) == (LONG, 2)
    assert [len(row.cells) for row in made.body[1:]] == [2, 2]
    # What fits in the first column stays there, and so do all other rows.
    assert [len(row.cells) for row in short.body] == [2, 2, 2]
    plain = table_of(headed(wide_rows=[]))
    assert plain.widths[0] > made.widths[0]
    assert [len(row.cells) for row in plain.body] == [2, 2, 2]


def test_a_line_with_something_beside_it_breaks_in_its_column():
    assert table_of(headed(drug="0.03")) == table_of(headed(drug="0.03", wide_rows=[]))


def test_a_line_over_the_columns_in_each_file(tmp_path):
    text = str(headed())
    assert LONG in text and len(text.splitlines()[0]) < len(LONG)
    for name, want in (("a.html", b'colspan="2"'), ("a.rtf", b"clmgf")):
        headed().save(tmp_path / name)
        assert want in (tmp_path / name).read_bytes()
    for name in ("a.pdf", "a.docx", "a.xlsx"):
        headed().save(tmp_path / name)


@pytest.mark.parametrize("said", [[9], "0", [-1]])
def test_wrong_wide_rows_of_an_object(said):
    with pytest.raises(tr.ReportError, match="wide_rows holds"):
        pages(headed(wide_rows=said))


def test_an_empty_line_between_blocks_of_indented_rows():
    data = pd.DataFrame(
        {
            "term": ["Any", "Skin", "Rash", "Itch", "Eye", "Pain"],
            "level": [0, 0, 1, 1, 0, 1],
            "drug": list("123456"),
        }
    )
    want = ["body", "blank", "body", "body", "body", "blank", "body", "body"]
    assert kinds(tr.Report(data, row_labels="term", indent="level")) == want
    # Spaces before the label say the same.
    data["term"] = ["Any", "Skin", "  Rash", "  Itch", "Eye", "  Pain"]
    data = data.drop(columns="level")
    assert kinds(tr.Report(data, row_labels="term")) == want


@pytest.mark.parametrize("part", [["", "", " ", " "], [None, None, "", ""]])
def test_a_section_without_a_name_has_no_label(part, made):
    data = pd.DataFrame({"part": part, "row": list("abcd"), "n": [1, 2, 3, 4]})
    report = tr.Report(data, row_labels="row", row_groups="part")
    assert set(kinds(report)) <= {"body", "blank"}


@pytest.mark.parametrize("grid", [False, True])
def test_no_rows(grid, made):
    report = tr.Report(pd.DataFrame(DATA).iloc[:0], row_groups="site").title("T")
    assert table_of(report).body[0].cells[0].plain == "No data"
    report = report.no_data("Nobody.")
    report = report.borders("all") if grid else report
    (row,) = table_of(report).body
    assert [(c.plain, c.columns) for c in row.cells] == [("Nobody.", 3)]
    assert row.cells[0].look.border_bottom
    assert pdf_lines(made(report, "pdf"))[0] == ["T", "arm id n", "Nobody."]


def test_the_width_of_the_table():
    table = table_of(small().page(width="100%"))
    assert sum(table.widths) == pytest.approx(9.0, abs=0.01)
    fixed = table_of(small().page(width="100%").cells(columns="id", width=1.0))
    assert fixed.widths[2] == 1.0
    assert sum(fixed.widths) == pytest.approx(9.0, abs=0.01)
    narrow = table_of(small().page(width="89mm"))
    assert sum(narrow.widths) == pytest.approx(89 / 25.4, abs=0.01)
    with pytest.raises(tr.ReportError, match=r"more than the 9\.00 in"):
        pages(small().page(width="12in"))


@pytest.mark.parametrize("call", ["id", "No."])
def test_a_width_for_each_column(call):
    report = small(columns=["id", "arm"]).column_headers({"id": "No.", "arm": "Group"})
    found = report.cells(width={call: 1, "Group": "20%"})
    assert table_of(found).widths == pytest.approx((1.0, 1.8), abs=0.001)
    one = report.cells(columns=call, width=1).cells(columns="arm", width="20%")
    assert table_of(found).widths == table_of(one).widths
    # A later width wins, and the same step can still say how all cells look.
    later = table_of(found.cells(width={"arm": "2in"}, bold=True))
    assert later.widths == (1.0, 2.0)
    assert all(cell.look.bold for row in later.body for cell in row.cells)


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda: small().cells(width={}), r"is empty.*'20%'"),
        (lambda: small().cells(width={"id": "wide"}), r"width= of 'id'.*not 'wide'"),
        (lambda: small().cells(width={"id": None}), r"width= of 'id'.*not None"),
        (lambda: small().cells(width={1: 2}), "names in quotes, not 1"),
        (lambda: table_of(small().cells(width={"idd": 1})), r"'idd'.*'id'"),
        (lambda: small().cells(columns="id", width={"id": 1}), "with columns="),
        (lambda: small().cells(rows="1", width={"id": 1}), "with rows="),
        (lambda: tr.Theme().cells(width={"id": 1}), "columns belong to one table"),
        (lambda: small().row_labels(width={"id": 1}), "number of inches"),
    ],
)
def test_wrong_widths_for_columns(make, message):
    with pytest.raises(tr.ReportError, match=message):
        make()


# ---- the themes -------------------------------------------------------------


def journal():
    data = tr.data.demographics()
    return (
        tr.Report(
            data, row_labels="stat_label", row_groups="variable", columns=["placebo"]
        )
        .column_headers({"placebo": "Placebo"}, n={"Placebo": 86})
        .row_labels(header="Characteristic")
        .title("Table 1. Baseline characteristics")
        .add_footnote({"SD": "standard deviation"})
        .theme("journal")
    )


def test_the_clinical_theme_is_the_usual_one():
    report = demo()
    assert table_of(report) == table_of(report.theme("clinical"))
    page = table_of(report).page
    assert (page.font, page.font_size, page.orientation) == (
        *("Courier New", 9),
        "landscape",
    )


def test_a_journal_table_follows_the_rules_of_journals(made):
    table = table_of(journal())
    page = table.page
    assert (page.font, page.font_size, page.orientation) == (
        *("Times New Roman", 10),
        "portrait",
    )
    assert "blank" not in [row.kind for row in table.body]
    cells = [c for row in (*table.header, *table.body) for c in row.cells]
    looks = [c.look for c in cells] + [t.look for t in (*table.titles, *table.notes)]
    for look in looks:
        assert look.border_left is look.border_right is look.background is None
        assert look.color is None
        for line in (look.border_top, look.border_bottom):
            assert line is None or line.color == "#000000"
    numbers = [row.cells[1] for row in table.body if len(row.cells) > 1]
    assert all(c.look.align == "center" for c in numbers)
    assert table.header[-1].cells[1].look.align == "center"
    assert table.titles[0].look.align == "left"
    assert not table.notes  # directly below the table
    assert table.body[-1].cells[0].plain == "Abbreviation: SD, standard deviation."
    for kind in ("rtf", "docx", "pdf"):
        assert made(journal(), kind)


def test_a_journal_title_stands_on_one_line_and_only_its_number_is_bold():
    def printed(*lines, **look):
        report = small().title(*lines, **look).theme("journal")
        return [
            [(piece.text, (piece.look or line.look).bold) for piece in line.text]
            for line in table_of(report).titles
        ]

    number, text = ("Table 1. ", True), ("By arm", False)
    assert printed("Table 1", "By arm") == [[number, text]]
    assert printed("Table 1.", "By arm") == [[number, text]]
    assert printed("eTable 3", "By arm", "In 2025") == [
        [("eTable 3. ", True), text],
        [("In 2025", False)],
    ]
    assert printed("Table 1") == [[("Table 1", True)]]
    assert printed("Table 1", "By arm", bold=True) == [[number, ("By arm", True)]]
    assert printed("Table 1", "By arm", bold=False) == [[("Table 1. ", False), text]]
    mixed = printed("Table 1", tr.markdown("By *arm*"))
    assert [piece[0] for piece in mixed[0]] == ["Table 1. ", "By ", "arm"]
    assert len(table_of(small().title("Table 1", "By arm")).titles) == 2


def test_a_step_wins_over_the_theme_in_any_order():
    ours = tr.Theme("journal").title(align="center", color="navy").page(size="a4")
    for report in (
        small().title("T", color="red").page(size="letter").theme(ours),
        small().theme(ours).title("T", color="red").page(size="letter"),
    ):
        table = table_of(report)
        look = table.titles[0].look
        assert (look.align, look.color) == ("center", "#FF0000")
        assert table.page.size == "letter" and table.page.orientation == "portrait"


def test_the_last_theme_replaces_the_one_before():
    ours = tr.Theme().title(color="navy")
    table = table_of(small().title("T").theme(ours).theme("journal"))
    assert table.titles[0].look.color is None


def test_a_theme_of_your_own():
    ours = tr.Theme().font("Arial", fontsize=8).page_header(right="Page {page}")
    ours = ours.borders("below table", linewidth=2).blank_lines(visible=False)
    table = table_of(small(row_groups="site").theme(ours))
    assert (table.page.font, table.page.font_size) == ("Arial", 8)
    assert table.page_header[0].right
    assert table.body[-1].cells[0].look.border_bottom.width == 2
    assert "blank" not in [row.kind for row in table.body]
    # Each step gives a new theme.
    first = tr.Theme()
    assert first.font("Arial") is not first and first.steps == ()


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda t: t.title("Table 1"), "belong to one table"),
        (lambda t: t.column_headers({"a": "A"}), "belong to one table"),
        (lambda t: t.column_headers(n={"A": 1}), "belongs to one table"),
        (lambda t: t.row_labels(header="Sex"), "belong to one table"),
        (lambda t: t.cells(rows="F", bold=True), "belong to one table"),
        (lambda t: t.borders("below", rows="F"), "belong to one table"),
        (lambda t: t.blank_lines(after="SEX"), "belong to one table"),
        (lambda t: t.page_breaks(keep_together="SEX"), "belong to one table"),
        (lambda t: t.font("No Such Font"), "no font 'No Such Font'"),
    ],
)
def test_what_has_no_place_in_a_theme(make, message):
    with pytest.raises(tr.ReportError, match=message):
        make(tr.Theme())


def test_no_theme_has_this_name():
    with pytest.raises(
        tr.ReportError, match=r"'journals' is not a theme.*mean 'journal'"
    ):
        small().theme("journals")
    with pytest.raises(tr.ReportError, match="no theme 'lancet'"):
        tr.Theme("lancet")


def test_p_values_of_a_journal():
    values = [0.3456, 0.0994, 0.04949, 0.001, 0.0004, 0.0042]
    printed = ["0.3456", "0.0994", "0.0495", "0.0010", "0.0004", "0.0042"]
    data = pd.DataFrame({"row": list("abcdef"), "p": printed})
    numbers = [{"p": {"p-value": value}} for value in values]
    report = tr.Report(Told(data, row_labels="row", numbers=numbers))

    def found(one):
        return [words(row)[1].strip("\u2007\u00a0") for row in table_of(one).body]

    assert found(report) == printed
    want = ["0.35", "0.099", "0.049", "0.001", "<0.001", "0.004"]
    assert found(report.theme("journal")) == want
    # A step wins.
    own = report.precision(**{"p-value": ".4f"}).theme("journal")
    assert found(own) == printed
    assert titles(report) == []


# ---- empty lines between sections of one row ---------------------------------


def parts(rows, **said):
    data = pd.DataFrame(rows, columns=["part", "row", "a"])
    return tr.Report(data, row_labels="row", row_groups="part", **said)


ONE_EACH = [("Baseline", "age, n", "2"), ("Safety", "Any event, n (%)", "2 (100)")]


def test_a_name_on_a_line_of_its_own_has_an_empty_line_above_it():
    want = ["group", "body", "blank", "group", "body"]
    report = parts(ONE_EACH)
    assert kinds(report) == want
    assert kinds(report.blank_lines(visible=False)) == ["group", "body"] * 2
    assert kinds(report.theme("journal")) == ["group", "body"] * 2
    # Name and row are one line, so there is nothing to set apart.
    lines = [("Age", "Age", "2"), ("Sex", "", "1"), ("Race", "Race", "3")]
    assert kinds(parts(lines)) == ["body"] * 3
    mixed = parts([*lines[:2], ONE_EACH[1], lines[2]])
    assert kinds(mixed) == ["body", "body", "blank", "group", "body", "blank", "body"]


def test_a_row_with_the_name_of_its_section_needs_to_be_the_only_one():
    rows = [("Age", "Age", "2"), ("Age", "Missing", "1")]
    assert kinds(parts(rows)) == ["group", "body", "body"]


def test_names_that_are_not_printed_in_rows_need_no_empty_line():
    report = parts(ONE_EACH)
    aside = parts(ONE_EACH, layout="tabular")
    assert kinds(aside) == ["body", "body"]
    assert kinds(report.row_groups(visible=False)) == ["body", "body"]
    assert kinds(parts([("", "x", "1"), ("", "y", "2")])) == ["body", "body"]


def test_sections_in_sections_of_one_row_have_an_empty_line_each():
    rows = [("Skin", "Mild", "Rash", "1"), ("Skin", "Severe", "Itch", "2")]
    data = pd.DataFrame(rows, columns=["soc", "grade", "term", "a"])
    report = tr.Report(data, row_labels="term", row_groups=["soc", "grade"])
    want = ["group", "group", "body", "blank", "group", "body"]
    assert kinds(report) == want
    hidden = report.row_groups("grade", visible=False)
    assert kinds(hidden) == ["group", "body", "body"]


def test_single_rows_in_a_section_with_a_name_stay_together():
    data = pd.DataFrame(
        {"part": "Skin", "term": list("abcd"), "level": [0, 0, 0, 1], "a": "1"}
    )
    report = tr.Report(data, row_labels="term", indent="level", row_groups="part")
    assert kinds(report) == ["group", "body", "body", "blank", "body", "body"]


def test_every_page_has_its_own_first_section():
    rows = [("F", *ONE_EACH[0]), ("F", *ONE_EACH[1]), ("M", *ONE_EACH[1])]
    data = pd.DataFrame(rows, columns=["sex", "part", "row", "a"])
    report = tr.Report(data, row_labels="row", row_groups="part", pages="sex")
    found = [[row.kind for row in table.body] for table in pages(report)]
    assert found == [["group", "body", "blank", "group", "body"], ["group", "body"]]


@pytest.mark.parametrize(
    ("lines", "printed"),
    [
        (("", "One"), ["One"]),
        (("Table 1", ""), ["Table 1"]),
        (("", "One", "Two"), ["One", "Two"]),
        (("Is this Table 1?", "One"), ["Is this Table 1? One"]),
        (("Table 1:", "One"), ["Table 1. One"]),
        (("Table 1!", "One"), ["Table 1! One"]),
        (("Table 1…", "One"), ["Table 1… One"]),
        ((" ", "One"), ["One"]),
        (("Table 1", " ", "Three"), ["Table 1. Three"]),
    ],
)
def test_a_journal_title_with_an_empty_line_or_its_own_sign(lines, printed):
    report = tr.Report(pd.DataFrame({"a": [1]})).theme("journal").title(*lines)
    shown = str(report).split("\n─")[0].strip().split("\n")
    assert [line.strip() for line in shown] == printed


def test_a_journal_title_that_is_only_a_number_is_bold():
    for lines in (("Table 1",), ("Table 1", "")):
        (title,) = table_of(small().theme("journal").title(*lines)).titles
        assert title.look.bold


def _lines_above(report):
    """The kind of each printed row, and if a line stands above all its cells."""
    rows = table_of(report).body
    return [
        (row.kind, {cell.look.border_top is not None for cell in row.cells})
        for row in rows
    ]


@pytest.mark.parametrize("where", ["all", "between rows"])
def test_lines_between_rows_are_also_at_group_headers_and_empty_rows(where):
    """No line stood below "Age" or around the empty row before "Sex"."""
    data = pd.DataFrame(
        {
            "what": ["Age", "Age", "Sex"],
            "stat": ["n", "Mean", "F"],
            "a": ["3", "40", "2"],
        }
    )
    report = tr.Report(data, row_labels="stat", row_groups="what").borders(where)
    got = _lines_above(report)
    assert [kind for kind, _ in got] == [
        "group",
        "body",
        "body",
        "blank",
        "group",
        "body",
    ]
    # The first row is below the line of the header.
    assert [line for _, line in got] == [{False}, *[{True}] * 5]


def test_a_line_between_row_groups_stays_above_their_headers():
    data = pd.DataFrame(
        {
            "what": ["Age", "Age", "Sex"],
            "stat": ["n", "Mean", "F"],
            "a": ["3", "40", "2"],
        }
    )
    report = tr.Report(data, row_labels="stat", row_groups="what")
    got = _lines_above(report.borders("between row groups"))
    assert {kind for kind, line in got if line == {True}} == {"group"}
