"""Labels over columns, pages, groups of columns, rows that stay together."""

import io
from itertools import pairwise

import pandas as pd
import pdfplumber
import polars as pl
import pytest
from readers import docx_parts, pdf_lines, plain, rtf_rows
from seen import column_headers, labels, looks, pages, texts, whole
from tables import ae, spans, wide

import tabreport as tr
from tabreport._formats.pdf_layout import lay_out
from tabreport._model import GREY

WIDE = {"id": ["x"], "a": [1], "b": [2], "c": [3], "d": [4]}


def small(columns=None):
    return tr.Report(pd.DataFrame(WIDE), columns=columns)


def header(table, kind="spanner"):
    """Text and number of columns of each cell in the rows of one kind."""
    return [
        [(c.plain, c.columns) for c in row.cells]
        for row in table.header
        if row.kind == kind
    ]


# ---- labels over columns ----------------------------------------------------


@pytest.mark.parametrize(
    ("over", "want"),
    [
        ({"id": "", "A": ["a"], "b": "b"}, [[("", 1), ("A", 1), ("", 1)]]),
        ({"id": "", "A": ["b", "a"]}, [[("", 1), ("A", 2)]]),
        (
            {"id": "", "A": {"a": "x", "b": "y"}, "B": ["c", "d"]},
            [[("", 1), ("A", 2), ("B", 2)]],
        ),
        # The same words over two pairs are still two labels.
        (
            {"id": "", "A": {"N": ["a", "b"]}, "B": {"N": ["c", "d"]}},
            [[("", 1), ("A", 2), ("B", 2)], [("", 1), ("N", 2), ("N", 2)]],
        ),
        (
            {"id": "", "A": {"a": "a", "B": ["b", "c"]}, "C": ["d"]},
            [
                [("", 1), ("A", 3), ("C", 1)],
                [("", 1), ("", 1), ("B", 2), ("", 1)],
            ],
        ),
    ],
)
def test_where_headers_over_columns_stand(over, want):
    columns = [name for name in WIDE if f"{name!r}" in str(over)]
    (table,) = pages(small(columns).column_headers(over))
    assert header(table) == want


def test_lines_of_the_header():
    report = small().column_headers({"id": "", "A": ["a", "b"], "c": "c"})
    first, below = pages(report)[0].header
    assert all(c.look.border_top for c in first.cells)
    assert [bool(c.look.border_bottom) for c in first.cells] == [0, 1, 0]
    assert first.cells[1].look.border_bottom.color == GREY
    assert not any(c.look.border_top for c in below.cells)
    assert all(c.look.border_bottom for c in below.cells)


def test_a_long_word_over_narrow_columns_gets_room():
    word = "W" * 40
    (alone,) = pages(small().column_headers({"id": "id", "a": "a", "b": "b"}))
    long = small().column_headers({"id": "id", word: ["a", "b"]})
    (table,) = pages(long)
    assert table.widths[0] == alone.widths[0]
    assert table.widths[1] == pytest.approx(table.widths[2])
    assert sum(table.widths[1:3]) * 72 > 40 * 5.4
    for band in lay_out(table).head:
        assert all(len(box.lines) == 1 for box in band.boxes)
    # A width that you set stays as it is.
    assert pages(long.cells(columns="a", width=0.5))[0].widths[1] == 0.5


@pytest.mark.parametrize(
    ("over", "message"),
    [
        ({"A": ["a"], "B": ["a"]}, "'a' is named twice"),
        ({"A": {"a": "a", "B": ["a"]}}, "'a' is named twice"),
        ({"A": []}, "'A' has no columns"),
        ({"A": ["aa"]}, "aa"),
        ({"": ["a"]}, "text"),
        ({1: ["a"]}, "text"),
        (["a"], "takes a dictionary"),
        ({}, "takes a dictionary"),
    ],
)
def test_wrong_labels(over, message):
    with pytest.raises(tr.ReportError, match=message):
        pages(small().column_headers(over))


def test_a_line_under_a_label_in_pdf_does_not_touch_the_next_one(made):
    report = small().column_headers({"id": "", "A": ["a", "b"], "B": ["c", "d"]})
    edges = [e / 20 for e in pages(report)[0].edges]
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


# ---- pages ------------------------------------------------------------------

SITES = {
    "site": ["s2", "s1", "s2", "s1"],
    "city": ["Rome", "Oslo", "Rome", "Oslo"],
    "x": ["a", "b", "c", "d"],
    "n": [1, 20, 300, 4],
}


def body(table):
    return [[plain(c.plain) for c in row.cells] for row in table.body]


@pytest.mark.parametrize("frame", [pd.DataFrame, pl.DataFrame])
def test_pages_come_as_in_the_data(frame):
    report = tr.Report(frame(SITES), pages="site", columns=["x", "n"])
    report = report.column_headers({"x": "x", "n": "n"})
    first, second = pages(report)
    assert header(first, "section") == [[("site: s2", 2)]]
    assert header(second, "section") == [[("site: s1", 2)]]
    assert body(first) == [["a", "1"], ["c", "300"]]
    assert body(second) == [["b", "20"], ["d", "4"]]
    # Same columns on every page, but numbers line up on each page alone.
    assert first.widths == second.widths
    assert first.body[0].cells[1].plain == "\u00a0\u00a01"
    assert second.body[1].cells[1].plain == "\u00a04"


def test_the_label_of_a_page():
    report = tr.Report(pd.DataFrame(SITES), pages=["site", "city"], columns=["x"])
    assert labels(report) == ["site: s2, city: Rome", "site: s1, city: Oslo"]
    named = report.column_headers({"site": "Site", "city": "City", "x": "X"})
    assert labels(named) == ["Site: s2, City: Rome", "Site: s1, City: Oslo"]
    # What the title names is not said twice.
    assert labels(named.title("Events, {site}")) == ["City: Rome", "City: Oslo"]
    assert labels(named.title("Events, {site}, {city}")) == []


def test_the_first_page_column_changes_slowest():
    data = pd.DataFrame(
        {
            "arm": ["P", "D", "P", "D", "P"],
            "sex": ["F", "M", "M", "F", None],
            "x": list("12345"),
        }
    )
    assert labels(tr.Report(data, pages=["arm", "sex"])) == [
        "arm: P, sex: F",
        "arm: P, sex: M",
        "arm: P, sex: Missing",
        "arm: D, sex: F",
        "arm: D, sex: M",
    ]


def test_a_value_is_never_read_as_markdown_or_as_a_name():
    data = pd.DataFrame({"s": ["*a* {x}"], "x": ["1"]})
    report = tr.Report(data, pages="s").title(tr.markdown("**T** {s}"))
    (title,) = pages(report)[0].titles
    assert "".join(piece.text for piece in title.text) == "T *a* {x}"


def test_numbers_of_subjects_by_page():
    n = {("s2", "n"): 9, ("s1", "n"): 5, ("all", "x"): 8}
    report = tr.Report(pd.DataFrame(SITES), pages="site", columns=["x", "n"])
    report = report.column_headers({"x": "x", "n": "n"}, n=n)
    first, second = pages(report)
    assert [c.plain for c in first.header[1].cells] == ["x\n(N=8)", "n\n(N=9)"]
    assert [c.plain for c in second.header[1].cells] == ["x\n(N=8)", "n\n(N=5)"]


def test_a_number_of_subjects_that_is_wide_on_one_page_only():
    n = {("s2", "n"): 9, ("s1", "n"): 123456789}
    report = tr.Report(pd.DataFrame(SITES), row_labels="x", pages="site", columns=["n"])
    report = report.column_headers({"n": "n"}, n=n)
    for table in pages(report):
        assert table.widths[1] * 72 >= len("(N=123456789)") * 5.4 + 2 * 5.4


def test_the_same_section_on_two_pages_has_two_labels():
    data = pd.DataFrame({"s": ["a", "b"], "g": ["G", "G"], "x": ["1", "2"]})
    for table in pages(tr.Report(data, row_groups="g", pages="s")):
        assert [row.kind for row in table.body] == ["group", "body"]


def test_a_missing_value_is_a_page_too():
    data = pd.DataFrame({"s": [None, "a"], "x": ["1", "2"]})
    assert labels(tr.Report(data, pages="s")) == ["s: a", "s: Missing"]


def test_a_table_without_rows_and_with_pages():
    (table,) = pages(tr.Report(pd.DataFrame({"s": [], "x": []}), pages="s"))
    assert body(table) == [["Nodata"]]


@pytest.mark.parametrize(
    ("words", "message"),
    [
        ({"pages": "sit"}, "site"),
        ({"pages": "site", "row_groups": "site"}, "'site' cannot be in"),
        ({"pages": ["site", "site"]}, "'site' cannot be in"),
        ({"row_labels": "site", "indent": "x"}, "whole numbers"),
    ],
)
def test_wrong_words_of_a_report(words, message):
    with pytest.raises(tr.ReportError, match=message):
        pages(tr.Report(pd.DataFrame(SITES), **words))


def test_a_page_that_the_title_does_not_know():
    with pytest.raises(tr.ReportError, match="sitte"):
        pages(tr.Report(pd.DataFrame(SITES), pages="site").title("{sitte}"))
    with pytest.raises(tr.ReportError, match="site"):
        pages(tr.Report(pd.DataFrame(SITES)).title("{site}"))


def test_something_must_be_left_to_print():
    data = pd.DataFrame({"a": ["1"], "b": ["2"]})
    with pytest.raises(tr.ReportError, match="column"):
        pages(tr.Report(data, row_groups="a", pages="b"))


def test_the_text_of_a_report_names_what_is_hidden():
    text = repr(tr.Report(pd.DataFrame(SITES), pages="site"))
    assert "site: s1" in text and "not shown" not in text
    some = tr.Report(
        pd.DataFrame(SITES), pages="site", columns=["city"]
    ).column_headers({"city": "C"})
    assert repr(some).endswith("Columns not shown: x, n")


# ---- groups of columns --------------------------------------------------------


def shown(table):
    return [c.plain for c in table.header[-1].cells]


@pytest.mark.parametrize(
    ("settings", "want"),
    [
        ({"column_groups": [["a", "b"], ["c", "d"]]}, ["id a b", "id c d"]),
        ({"column_groups": [["a"], ["b", "c", "d"]]}, ["id a", "id b c d"]),
        (
            {"column_groups": [["id", "a"], ["b", "c", "d"]], "repeat_columns": []},
            ["id a", "b c d"],
        ),
        (
            {
                "column_groups": [["b", "c"], ["d"]],
                "repeat_columns": ["id", "a"],
            },
            ["id a b c", "id a d"],
        ),
    ],
)
def test_columns_of_each_page(settings, want):
    tables = pages(small().page_breaks(**settings))
    assert [" ".join(shown(t)) for t in tables] == want
    assert [t.panel for t in tables] == list(range(len(want)))


@pytest.mark.parametrize(
    ("groups", "message"),
    [
        ([["a", "b"], ["c"]], "leaves out 'd'"),
        ([["a", "b"], ["b", "c", "d"]], "names 'b' twice"),
        ([["a", "b"], ["c", "dd"]], "dd"),
    ],
)
def test_wrong_groups_of_columns(groups, message):
    with pytest.raises(tr.ReportError, match=message):
        pages(small().page_breaks(column_groups=groups))


def test_groups_of_columns_by_their_label():
    over = {"id": "id", "Low": ["a", "b"], "High": ["c", "d"]}
    report = small().column_headers(over).page_breaks(column_groups=[["High"], ["Low"]])
    assert [shown(t) for t in pages(report)] == [["id", "c", "d"], ["id", "a", "b"]]


def test_a_label_goes_over_both_pages():
    report = small().column_headers({"id": "", "All": ["a", "b", "c", "d"]})
    report = report.page_breaks(column_groups=[["a", "b"], ["c", "d"]])
    assert [header(t) for t in pages(report)] == [[[("", 1), ("All", 2)]]] * 2


def test_each_group_has_the_whole_page_for_its_columns():
    long = "word " * 40
    data = pd.DataFrame({"id": ["x"], "a": [long], "b": [long]})
    (one,) = pages(tr.Report(data))
    parts = pages(tr.Report(data).page_breaks(column_groups=[["a"], ["b"]]))
    assert all(part.widths[1] > one.widths[1] * 1.5 for part in parts)
    assert all(sum(part.widths) <= part.page.available + 1e-9 for part in parts)


def test_every_page_comes_with_every_group():
    report = tr.Report(pd.DataFrame(SITES), pages="site", row_labels="x")
    report = report.page_breaks(column_groups=[["city"], ["n"]])
    got = [(t.panel, header(t, "section")[0][0][0]) for t in pages(report)]
    assert got == [(0, "site: s2"), (0, "site: s1"), (1, "site: s2"), (1, "site: s1")]


def test_a_table_that_is_too_wide_goes_on_on_the_next_page():
    """The font never gets smaller, and the row labels are printed again."""
    data = {"term": ["Headache"], **{f"arm {i}": ["W" * 18] for i in range(9)}}
    report = tr.Report(pd.DataFrame(data), row_labels="term")
    tables = pages(report)
    assert len(tables) == 2
    assert all(texts_of(t)[0][0] == "Headache" for t in tables)
    printed = [name for t in tables for name in shown(t)[1:]]
    assert printed == [f"arm {i}" for i in range(9)]
    assert {t.page.font_size for t in tables} == {9}
    # A screen shows the table in one piece.
    (one,) = whole(report)
    assert sum(one.widths) > one.page.available


def texts_of(table):
    return [[c.plain.strip() for c in row.cells] for row in table.body]


# ---- "(continued)" ----------------------------------------------------------


def long():
    sex = ["F"] * 60 + ["M"] * 5
    data = pd.DataFrame({"sex": sex, "subject": ["x"] * 65, "measure": ["y" * 30] * 65})
    return tr.Report(data, pages="sex").title("Listing 1")


def test_the_label_of_a_page_says_that_the_table_goes_on(made):
    found = pdf_lines(made(long(), "pdf"))
    want = ["sex: F", "sex: F (continued)", "sex: M"]
    assert [page[:2] for page in found] == [["Listing 1", one] for one in want]
    # Every page starts at the same height.
    layout = lay_out(pages(long())[0])
    heights = {sum(b.height for b in h) for h in (layout.head, layout.head_later)}
    assert len(heights) == 1


def test_word_and_rtf_say_it_only_for_the_next_columns(made):
    """Word makes the pages itself and repeats the same rows on each of them."""
    report = long().page_breaks(column_groups=[["subject"], ["measure"]])
    report = report.page_breaks(repeat_columns=[])
    want = ["sex: F", "sex: M", "sex: F (continued)", "sex: M (continued)"]
    assert [
        r[0].strip() for r in rtf_rows(made(report, "rtf")) if "sex" in r[0]
    ] == want
    word = docx_parts(made(report, "docx"))["word/document.xml"]
    assert word.count("(continued)") == 2


def test_another_text_for_continued(made):
    more = long().replace_text({"(continued)": "(cont.)"})
    assert pdf_lines(made(more, "pdf"))[1][1] == "sex: F (cont.)"
    none = long().replace_text({"(continued)": ""})
    assert pdf_lines(made(none, "pdf"))[1][1] == "sex: F"


def test_a_title_never_says_continued(made):
    for report in (ae().page(fontsize=12), wide()):
        found = pdf_lines(made(report, "pdf"))
        assert len(found) > 1
        assert not any("(continued)" in line for page in found for line in page[:3])


# ---- rows that stay together ------------------------------------------------


@pytest.mark.parametrize("size", [1, 2, 3, 7])
def test_a_block_is_never_divided(size):
    keys = ["a"] * size + ["b"] * 5
    data = pd.DataFrame({"k": keys, "x": ["x"] * len(keys)})
    (table,) = pages(tr.Report(data).page_breaks(keep_together="k"))
    got = "".join(str(int(row.keep)) for row in table.body)
    assert got == "1" * (size - 1) + "0" + "11110"


def test_a_block_ends_with_its_page():
    data = pd.DataFrame({"s": list("aaaaabbb"), "k": ["k"] * 8, "x": ["x"] * 8})
    report = tr.Report(data, pages="s").page_breaks(keep_together="k")
    assert [[row.keep for row in t.body] for t in pages(report)] == [
        [1, 1, 1, 1, 0],
        [1, 1, 0],
    ]


def test_keep_together_needs_something_to_keep():
    data = pd.DataFrame({"k": ["a", "b"], "x": ["1", "2"]})
    with pytest.raises(tr.ReportError, match="neither"):
        pages(tr.Report(data).page_breaks(keep_together=True))
    with pytest.raises(tr.ReportError, match="kk"):
        pages(tr.Report(data).page_breaks(keep_together="kk"))
    pages(tr.Report(data).page_breaks(keep_together=False))
    # A table without rows has nothing to divide, so it stops nobody's program.
    assert len(pages(tr.Report(data.head(0)).page_breaks(keep_together=True))) == 1


def socs():
    data = tr.data.adverse_events()
    both = zip(data.term, data.row_type, strict=True)
    return [plain(term) for term, kind in both if kind == "soc"]


def test_no_block_is_divided_if_they_stay_together(made):
    more = 0
    for lines in range(1, 12):
        report = ae().title(*["Title"] * lines)
        for page in pdf_lines(made(report, "pdf"))[1:]:
            top = page[lines + 2]
            assert any(plain(top).startswith(name) for name in socs())
            assert "(continued)" not in top
            more += 1
    assert more, "every table fitted one page"


def test_a_block_that_goes_on_says_so_again(made):
    """Without `keep_together` a page may end inside a block, never below its name."""
    seen = 0
    for lines in range(1, 12):
        report = ae().title(*["Title"] * lines).page_breaks(keep_together=False)
        found = pdf_lines(made(report, "pdf"))
        for before, page in pairwise(found):
            top = page[lines + 2]
            assert any(plain(top).startswith(name) for name in socs())
            seen += "(continued)" in top
            last = [line for line in before if "counted" not in line][-1]
            assert not any(plain(last).startswith(name) for name in socs())
    assert seen, "no page ever started inside a block"


def test_page_steps_change_only_what_they_name():
    report = small().page(size="a4").page_breaks(column_groups=[["a", "b"], ["c", "d"]])
    again = report.page(fontsize=8).page_breaks(repeat_columns="id")
    assert len(pages(again)) == 2
    assert pages(again)[0].page.size == pages(report)[0].page.size
    assert column_headers(again)[-1] == ["id", "a", "b"]
    assert texts(again) == [["x", "1", "2"]]


# ---- sections whose rows do not follow each other ----------------------------------


@pytest.mark.parametrize("layout", ["compact", "tabular"])
def test_the_rows_of_a_row_group_are_printed_together(layout):
    data = {"region": ["EU", "AS", "EU", "AS"], "city": [*"abcd"], "n": [1, 2, 3, 4]}
    report = tr.Report(
        pd.DataFrame(data), row_labels="city", row_groups="region", layout=layout
    ).cells(rows={"n": 3}, bold=True)
    rows = [[cell for cell in row if cell] for row in texts(report)]
    if layout == "compact":
        assert rows == [
            *(["EU"], ["a", "1"], ["c", "3"], []),
            *(["AS"], ["b", "2"], ["d", "4"]),
        ]
    else:
        assert rows == [["EU", "a", "1"], ["c", "3"], [], ["AS", "b", "2"], ["d", "4"]]
    bold = [
        row for row, look in zip(rows, looks(report, "bold"), strict=True) if look[-1]
    ]
    assert ["c", "3"] in bold and ["b", "2"] not in bold


def test_an_inner_section_belongs_to_its_outer_one():
    data = pd.DataFrame(
        {
            "test": ["ALT", "ALT", "AST", "ALT", "", "AST", ""],
            "visit": ["W4", "W8", "W4", "W4", "", "W4", ""],
            "row": [*"abcdefg"],
        }
    )
    report = tr.Report(data, row_labels="row", row_groups=["test", "visit"])
    rows = [row[0] for row in texts(report) if row[0]]
    assert rows == ["ALT", "W4", "a", "d", "W8", "b", "AST", "W4", "c", "f", "e", "g"]
    # On each page for itself.
    data["page"] = [1, 2, 1, 1, 2, 1, 2]
    report = tr.Report(
        data, row_labels="row", row_groups=["test", "visit"], pages="page"
    )
    first, second = (
        [row.cells[0].plain.strip() for row in table.body if row.cells[0].plain.strip()]
        for table in pages(report)
    )
    assert first == ["ALT", "W4", "a", "d", "AST", "W4", "c", "f"]
    assert second == ["ALT", "W8", "b", "e", "g"]


def test_rows_without_a_section_stay_where_they_are():
    data = pd.DataFrame(
        {"s": ["", "", "A", "A", "", "B"], "row": [*"abcdef"], "n": [*"123456"]}
    )
    rows = texts(tr.Report(data, row_labels="row", row_groups="s"))
    assert [row[0] for row in rows if row[0]] == [
        "a",
        "b",
        "A",
        "c",
        "d",
        "e",
        "B",
        "f",
    ]
