"""Headings over columns, sections, panels, and rows that stay together."""

import inspect
import io

import pandas as pd
import pdfplumber
import polars as pl
import pytest
from readers import docx_parts, pdf_lines, plain, rtf_rows
from tables import ae, spans, wide

import tabreport as tr
from tabreport._formats.pdf_layout import lay_out
from tabreport._model import GREY
from tabreport._resolve import resolve

WIDE = {"id": ["x"], "a": [1], "b": [2], "c": [3], "d": [4]}


def tables_of(report):
    return resolve(report._data, report._says)


def small(**columns):
    return tr.Report(pd.DataFrame(columns or WIDE))


def header(table, kind="spanner"):
    """Text and number of columns of each cell in the rows of one kind."""
    return [
        [(c.plain, c.columns) for c in row.cells]
        for row in table.header
        if row.kind == kind
    ]


# ---- spanners ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("spanners", "want"),
    [
        ({"A": "a"}, [[("", 1), ("A", 1), ("", 3)]]),
        ({"A": ["b", "a"]}, [[("", 1), ("A", 2), ("", 2)]]),
        ({"A": ["a", "b"], "B": ["c", "d"]}, [[("", 1), ("A", 2), ("B", 2)]]),
        # The same words over two pairs are still two headings.
        (
            {"A": {"N": ["a", "b"]}, "B": {"N": ["c", "d"]}},
            [[("", 1), ("A", 2), ("B", 2)], [("", 1), ("N", 2), ("N", 2)]],
        ),
        (
            {"A": ["a", {"B": ["b", "c"]}], "C": "d"},
            [
                [("", 1), ("A", 3), ("C", 1)],
                [("", 1), ("", 1), ("B", 2), ("", 1)],
            ],
        ),
    ],
)
def test_where_headings_stand(spanners, want):
    (table,) = tables_of(small().spanners(spanners))
    assert header(table) == want


def test_lines_of_the_header():
    (table,) = tables_of(small().spanners({"A": ["a", "b"]}))
    first, labels = table.header
    assert all(c.look.border_top for c in first.cells)
    assert [bool(c.look.border_bottom) for c in first.cells] == [0, 1, 0]
    assert first.cells[1].look.border_bottom.color == GREY
    assert not any(c.look.border_top for c in labels.cells)
    assert all(c.look.border_bottom for c in labels.cells)


def test_a_long_word_over_narrow_columns_gets_room():
    word = "W" * 40
    (plain_one,) = tables_of(small())
    (table,) = tables_of(small().spanners({word: ["a", "b"]}))
    assert table.widths[0] == plain_one.widths[0]
    assert table.widths[1] == pytest.approx(table.widths[2])
    assert sum(table.widths[1:3]) * 72 > 40 * 5.4
    for band in lay_out(table).head:
        assert all(len(box.lines) == 1 for box in band.boxes)
    # A width that you set stays as it is.
    fixed = small().spanners({word: ["a", "b"]}).style(columns="a", width=0.5)
    assert tables_of(fixed)[0].widths[1] == 0.5


@pytest.mark.parametrize(
    ("spanners", "message"),
    [
        ({"A": ["a", "c"]}, "'b' is between them"),
        ({"A": [{"B": ["a", "c"]}, "b"]}, "'b' is between them"),
        ({"A": ["a"], "B": ["a"]}, "'a' has two headings"),
        ({"A": ["a", {"B": "a"}]}, "'a' has two headings"),
        ({"A": []}, "no columns are named under 'A'"),
        ({"A": ["aa"]}, "aa"),
        ({"": ["a"]}, "a heading must be text"),
        ({1: ["a"]}, "a heading must be text"),
        (["a"], "needs a dictionary"),
    ],
)
def test_wrong_spanners(spanners, message):
    with pytest.raises(tr.ReportError, match=message):
        tables_of(small().spanners(spanners))


def test_a_heading_needs_a_column_that_is_shown():
    data = pd.DataFrame(WIDE)
    with pytest.raises(ValueError, match="'c' is not shown"):
        tr.Report(data, columns=["id", "a"]).spanners({"A": ["a", "c"]})


def test_spanners_can_be_replaced_and_taken_away():
    report = small().spanners({"A": "a"})
    assert header(tables_of(report.spanners({"B": "a"}))[0])[0][1] == ("B", 1)
    assert header(tables_of(report.spanners(None))[0]) == []


def test_a_line_under_a_heading_in_pdf_does_not_touch_the_next_one(made):
    report = small().spanners({"A": ["a", "b"], "B": ["c", "d"]})
    edges = [e / 20 for e in tables_of(report)[0].edges]
    with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
        lines = file.pages[0].lines
        x = min(line["x0"] for line in lines)
        short = [
            (line["x0"] - x, line["x1"] - x)
            for line in lines
            if line["x1"] - line["x0"] < edges[-1] - 1
        ]
    want = [(edges[0] + 5.4, edges[2] - 5.4), (edges[2] + 5.4, edges[4] - 5.4)]
    assert sorted(short) == [pytest.approx(w, abs=0.1) for w in want]


def test_both_levels_reach_the_pdf(made):
    (page,) = pdf_lines(made(spans(), "pdf"))
    assert page[3:7] == [
        "Treatment",
        "Active drug",
        "Placebo 50 mg 100 mg Total",
        "Statistic N=86 N=96 N=72 N=254",
    ]


# ---- sections ---------------------------------------------------------------

SITES = {
    "site": ["s2", "s1", "s2", "s1"],
    "city": ["Rome", "Oslo", "Rome", "Oslo"],
    "x": ["a", "b", "c", "d"],
    "n": [1, 20, 300, 4],
}


def body(table):
    return [[plain(c.plain) for c in row.cells] for row in table.body]


def test_a_section_line_of_a_table_without_sections():
    """The same line as `split_by()` prints: at the left, bold, with room around it."""
    data = pd.DataFrame({"s": ["F"], "x": ["1"]})
    base = tr.Report(data, columns=["x"]).title("T")
    (split,) = tables_of(base.split_by("s", label="Sex: {s}"))
    (line,) = tables_of(base.section("Sex: F"))
    assert line == split
    # A second call replaces the first, and None removes the line.
    assert tables_of(base.section("no").section("Sex: F")) == (split,)
    assert tables_of(base.section("Sex: F").section(None)) == tables_of(base)
    # A line is text: two curly brackets print one, and a pattern works.
    (table,) = tables_of(base.section(tr.markdown("*n* {{x}}")))
    assert header(table, "section") == [[("n {x}", 1)]]


def test_a_section_line_with_a_note_and_a_look():
    report = small().section("Women").footnote("Not pregnant.", part="section")
    report = report.style(part="section", align="center")
    (table,) = tables_of(report)
    (cell,) = table.header[0].cells
    assert (plain(cell.plain), cell.look.align) == ("Womena", "center")
    assert "Not pregnant." in "".join(piece.text for piece in table.notes[0].text)


def test_a_section_line_of_a_table_without_rows():
    (table,) = tables_of(tr.Report(pd.DataFrame({"x": []})).section("Women"))
    assert header(table, "section") == [[("Women", 1)]]


@pytest.mark.parametrize("frame", [pd.DataFrame, pl.DataFrame])
def test_sections_come_as_in_the_data(frame):
    report = tr.Report(frame(SITES), columns=["x", "n"]).split_by("site")
    first, second = tables_of(report)
    assert header(first, "section") == [[("site: s2", 2)]]
    assert header(second, "section") == [[("site: s1", 2)]]
    assert body(first) == [["a", "1"], ["c", "300"]]
    assert body(second) == [["b", "20"], ["d", "4"]]
    # Same columns on every page, but numbers line up in each section alone.
    assert first.widths == second.widths
    assert first.body[0].cells[1].plain == "\u00a0\u00a01"
    assert second.body[1].cells[1].plain == "\u00a04"


def test_the_label_of_a_section():
    data = pd.DataFrame(SITES)
    report = tr.Report(data, columns={"site": "Site {no}", "x": "X"})
    (one, _) = tables_of(report.split_by("site"))
    assert header(one, "section") == [[("Site {no}: s2", 1)]]
    label = tr.markdown("*{city}* ({site})")
    (one, _) = tables_of(report.split_by("site", label=label))
    (cell,) = one.header[0].cells
    assert cell.plain == "Rome (s2)"
    assert cell.text[0].look.italic


def test_a_value_is_never_read_as_markdown_or_as_a_name():
    data = pd.DataFrame({"s": ["*a* {x}"], "x": ["1"]})
    report = tr.Report(data).split_by("s", label=tr.markdown("**{s}**"))
    (cell,) = tables_of(report)[0].header[0].cells
    assert cell.plain == "*a* {x}"


def test_numbers_of_subjects_by_section():
    report = tr.Report(pd.DataFrame(SITES), columns=["x", "n"]).show_n({"n": 9, "x": 8})
    report = report.split_by("site", show_n={"s1": {"n": 5}})
    first, second = tables_of(report)
    assert [c.plain for c in first.header[1].cells] == ["x\nN=8", "n\nN=9"]
    assert [c.plain for c in second.header[1].cells] == ["x\nN=8", "n\nN=5"]


def test_the_same_group_in_two_sections_has_two_headings():
    data = pd.DataFrame({"s": ["a", "b"], "g": ["G", "G"], "x": ["1", "2"]})
    for table in tables_of(tr.Report(data).groups("g").split_by("s")):
        assert [row.kind for row in table.body] == ["group", "body"]


def test_a_group_of_one_row_is_counted_in_its_section():
    # "G" without a label of its own prints as one line, in both sections.
    data = pd.DataFrame({"s": ["a", "b"], "g": ["G", "G"], "x": ["", ""], "n": [1, 2]})
    tables = tables_of(tr.Report(data).groups("g").split_by("s"))
    assert [body(table) for table in tables] == [[["G", "1"]], [["G", "2"]]]


def test_a_number_of_subjects_that_is_wide_in_one_section_only():
    report = tr.Report(pd.DataFrame(SITES), columns=["x", "n"])
    report = report.split_by("site", show_n={"s1": {"n": 123456789}})
    for table in tables_of(report):
        assert table.widths[1] * 72 >= len("N=123456789") * 5.4 + 2 * 5.4


def test_a_missing_value_is_a_section_too():
    data = pd.DataFrame({"s": ["a", None], "x": ["1", "2"]})
    tables = tables_of(tr.Report(data).split_by("s"))
    assert [header(t, "section")[0][0][0] for t in tables] == ["s: a", "s: "]


def test_no_rows_and_no_split():
    data = pd.DataFrame({"s": [], "x": []})
    (table,) = tables_of(tr.Report(data).split_by("s"))
    assert body(table) == [["Nodataavailabletoreport"]]
    assert len(tables_of(small().split_by("id").split_by(None))) == 1


@pytest.mark.parametrize(
    ("step", "message"),
    [
        (lambda r: r.split_by("sit"), "site"),
        (lambda r: r.split_by("site", label="{sitte}"), "sitte"),
        (lambda r: r.split_by("site", label="{x}"), "{x} has several values"),
        (lambda r: r.split_by("site", show_n={"s3": {}}), "'s3', which is not in"),
        (lambda r: r.split_by("site", show_n={"s1": {"y": 1}}), "'y'"),
        (lambda r: r.split_by("site").section("A"), "Write the text in label="),
        (lambda r: r.section("A").split_by("site"), "Write the text in label="),
        (lambda r: r.section(""), "needs a text"),
        (lambda r: r.section(1), "takes lines of text"),
        (lambda r: r.section("{site}"), "{site}"),
        (lambda r: r.split_by("site").groups("site"), "both groups"),
        (lambda r: r.groups("site").split_by("site"), "both groups"),
    ],
)
def test_wrong_sections(step, message):
    with pytest.raises(tr.ReportError, match=message):
        tables_of(step(tr.Report(pd.DataFrame(SITES))))


def test_something_must_be_left_to_print():
    data = pd.DataFrame({"a": ["1"], "b": ["2"], "c": ["3"]})
    with pytest.raises(ValueError, match="no other column is left"):
        tr.Report(data, columns=["a", "b"]).groups("a").split_by("b")
    with pytest.raises(ValueError, match="'c' is not shown"):
        tr.Report(data, columns=["a"]).split_by("b", show_n={"2": {"c": 1}})


def test_the_text_of_a_report_names_what_is_hidden():
    text = repr(tr.Report(pd.DataFrame(SITES)).split_by("site"))
    assert "site: s1" in text and "not shown" not in text
    text = repr(tr.Report(pd.DataFrame(SITES), columns=["city"]).split_by("site"))
    assert text.endswith("Columns not shown: x, n")


# ---- panels -----------------------------------------------------------------


def shown(table):
    return [c.plain for c in table.header[-1].cells]


@pytest.mark.parametrize(
    ("settings", "want"),
    [
        ({"panels": 2}, [["id", "a", "b"], ["id", "c", "d"]]),
        ({"panels": 3}, [["id", "a", "b"], ["id", "c"], ["id", "d"]]),
        ({"panels": 9}, [["id", "a"], ["id", "b"], ["id", "c"], ["id", "d"]]),
        ({"panels": 2, "repeat_columns": []}, [["id", "a", "b"], ["c", "d"]]),
        (
            {"panels": 2, "repeat_columns": ["id", "a"]},
            [["id", "a", "b", "c"], ["id", "a", "d"]],
        ),
        ({"panels": None}, [["id", "a", "b", "c", "d"]]),
    ],
)
def test_columns_of_each_panel(settings, want):
    tables = tables_of(small().page(**settings))
    assert [shown(t) for t in tables] == want
    assert [t.panel for t in tables] == list(range(len(want)))


def test_a_heading_goes_over_both_panels():
    report = small().spanners({"All": ["a", "b", "c", "d"]}).page(panels=2)
    assert [header(t) for t in tables_of(report)] == [[[("", 1), ("All", 2)]]] * 2


def test_each_panel_has_the_whole_page_for_its_columns():
    long = "word " * 40
    data = pd.DataFrame({"id": ["x"], "a": [long], "b": [long]})
    whole = tables_of(tr.Report(data))[0]
    parts = tables_of(tr.Report(data).page(panels=2))
    assert all(part.widths[1] > whole.widths[1] * 1.5 for part in parts)
    assert all(sum(part.widths) <= part.page.available + 1e-9 for part in parts)


def test_every_section_comes_on_every_panel():
    data = pd.DataFrame(SITES)
    tables = tables_of(tr.Report(data).split_by("site").page(panels=2))
    got = [(t.panel, header(t, "section")[0][0][0]) for t in tables]
    assert got == [(0, "site: s2"), (0, "site: s1"), (1, "site: s2"), (1, "site: s1")]


@pytest.mark.parametrize("panels", [0, 1.5, "2", True])
def test_wrong_number_of_panels(panels):
    with pytest.raises(ValueError, match="whole number"):
        small().page(panels=panels)


# ---- "(continued)" ----------------------------------------------------------


def test_continued_in_word_and_rtf_is_only_on_panels(made):
    titles = [r[0] for r in rtf_rows(made(wide(), "rtf")) if "Table" in r[0]]
    assert titles == ["Table 14.1.1", "Table 14.1.1 (continued)"]
    word = docx_parts(made(wide(), "docx"))["word/document.xml"]
    assert word.count("(continued)") == 1
    assert b"(continued)" not in made(ae(), "rtf")


def test_continued_in_pdf_is_on_every_page_but_the_first(made):
    pages = pdf_lines(made(ae().page(font_size=12), "pdf"))
    assert len(pages) == 3
    assert ["(continued)" in page for page in pages] == [False, True, True]
    pages = pdf_lines(made(wide(), "pdf"))
    assert ["(continued)" in page for page in pages] == [False, True]


def test_continued_without_titles(made):
    data = pd.DataFrame({"subject": ["x"] * 60, "measure": ["y"] * 60})
    report = tr.Report(data).page(continuation="(more)", panels=2, repeat_columns=[])
    pages = pdf_lines(made(report, "pdf"))
    assert [page[0] for page in pages] == ["subject", "(more)", "(more)", "(more)"]
    titles = [r[0] for r in rtf_rows(made(report, "rtf")) if "more" in r[0]]
    assert titles == ["(more)"]
    # The first page keeps the room, so every page starts at the same height.
    heights = {
        sum(b.height for b in head)
        for table in tables_of(report)
        for layout in [lay_out(table)]
        for head in (layout.head, layout.head_later)
    }
    assert len(heights) == 1
    (table,) = tables_of(tr.Report(data))
    assert len(lay_out(table).head) == 1


# ---- rows that stay together ------------------------------------------------


@pytest.mark.parametrize(
    ("size", "want"),
    [
        (1, "0"),
        (2, "10"),
        (3, "110"),
        (4, "1110"),
        (5, "11010"),
        (7, "1100010"),
    ],
)
def test_first_and_last_rows_of_a_block_stay_together(size, want):
    keys = ["a"] * size + ["b"] * 5
    data = pd.DataFrame({"k": keys, "x": ["x"] * len(keys)})
    says = tr.Report(data).page(keep_together="k", keep_rows=(3, 2))
    (table,) = tables_of(says)
    got = "".join(str(int(row.keep)) for row in table.body)
    assert got == want + "11010"


def test_a_block_ends_with_its_section():
    data = pd.DataFrame({"s": list("aaaaabbb"), "k": ["k"] * 8, "x": ["x"] * 8})
    report = tr.Report(data).split_by("s").page(keep_together="k", keep_rows=(3, 2))
    tables = tables_of(report)
    assert [[row.keep for row in t.body] for t in tables] == [
        [1, 1, 0, 1, 0],
        [1, 1, 0],
    ]


def test_no_block_is_torn_at_all_if_nothing_is_said(made):
    data = tr.data.adverse_events()
    socs = [
        plain(t) for t, k in zip(data.term, data.row_type, strict=True) if k == "soc"
    ]
    more = 0
    for lines in range(1, 12):
        report = ae().title(*["Title"] * lines).page(keep_rows="all")
        for page in pdf_lines(made(report, "pdf"))[1:]:
            assert any(plain(page[lines + 3]).startswith(name) for name in socs)
            more += 1
    assert more, "every table fitted one page"


def test_no_block_is_torn_near_its_ends(made):
    data = tr.data.adverse_events()
    names = {
        plain(t): (s, i)
        for i, (t, s) in enumerate(zip(data.term, data.soc, strict=True))
    }
    order = list(data.soc)
    starts = {s: order.index(s) for s in order}
    sizes = {s: order.count(s) for s in order}
    seen = 0
    for lines in range(1, 12):
        report = ae().title(*["Title"] * lines)
        for page in pdf_lines(made(report, "pdf"))[1:]:
            top = page[lines + 3]
            name = next(n for n in names if plain(top).startswith(n))
            soc, at = names[name]
            inside = at - starts[soc]
            assert inside == 0 or 3 <= inside <= sizes[soc] - 2
            seen += inside > 0
    assert seen, "no page ever started inside a block"


def test_page_settings_change_only_what_they_name():
    report = small().page(panels=2, continuation="more", keep_together="a")
    again = report.page(font_size=8)
    assert again._says.panels == 2
    assert again._says.continuation == "more"
    assert again.page(continuation=None)._says.continuation == "more"
    assert again.page(continuation="")._says.continuation == ""
    assert again.page(keep_together=False)._says.keep_together == ()


def test_every_setting_that_you_can_leave_out_is_none():
    # What a reader sees in the reference is what Python does.
    for step in (tr.Report.style, tr.Report.page):
        words = inspect.signature(step).parameters
        assert {one.default for key, one in words.items() if key != "self"} == {None}
    with pytest.raises(ValueError, match="aa"):
        small().page(keep_together=["aa"])
