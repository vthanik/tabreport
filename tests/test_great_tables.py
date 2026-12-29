"""Tables made with ``great_tables``, saved in every format and read back."""

import io
import re
import sys
import warnings
import zipfile
from itertools import pairwise

import docx
import pandas as pd
import pdfplumber
import pytest
import readers
from docx.oxml.ns import qn
from great_tables import GT, GTI, html, loc, md, style

import tabular_report as tr
from tabular_report._great_tables import from_html, lay_out
from tabular_report._settings import Settings

SALES = pd.DataFrame(
    {
        "area": ["North", "North", "South"],
        "product": ["Keyboard", "Mouse", "Monitor"],
        "units": [120, 310, 45],
        "revenue": [5988.0, 6045.5, 10305.0],
    }
)


@pytest.fixture
def sales():
    return (
        GT(SALES, rowname_col="product", groupname_col="area")
        .tab_header("Sales by product", "All *shops*")
        .tab_spanner("Numbers", ["units", "revenue"])
        .fmt_number("revenue", decimals=2)
        .cols_label(units="Units", revenue="Revenue")
        .tab_style(
            [style.text(weight="bold", color="white"), style.fill("navy")],
            loc.body(columns="revenue", rows=[1]),
        )
        .tab_source_note(md("Online sales **only**."))
    )


def plain(data=SALES, **options):
    return GT(data).tab_options(**options)


def saved(report):
    """The finished tables that every file is written from."""
    return report._paged(report._says)


def finished(table):
    return saved(tr.Report(table))[0]


def rows(table):
    """Row kinds and texts of the finished table."""
    lines = (*table.header, *table.body)
    return [(r.kind, [c.plain for c in r.cells if c.rows]) for r in lines]


def cell(table, text):
    lines = (*table.header, *table.body)
    return next(c for r in lines for c in r.cells if c.plain == text)


# ---- the finished table -----------------------------------------------------


def test_every_part_of_the_table_is_there(sales):
    assert rows(finished(sales)) == [
        ("title", ["Sales by product"]),
        ("title", ["All *shops*"]),
        ("spanner", ["", "Numbers"]),
        ("body", ["Units", "Revenue"]),
        ("group", ["North"]),
        ("body", ["Keyboard", "120", "5,988.00"]),
        ("body", ["Mouse", "310", "6,045.50"]),
        ("group", ["South"]),
        ("body", ["Monitor", "45", "10,305.00"]),
        ("body", ["Online sales only."]),
    ]


def test_the_look_is_kept(sales):
    table = finished(sales)
    look = cell(table, "6,045.50").look
    assert (look.bold, look.color, look.background) == (True, "#FFFFFF", "#000080")
    assert look.align == "right"
    assert (look.pad_top, look.pad_left) == (6, 3.75)
    assert look.border_top.color == "#D3D3D3"
    assert table.page.font_size == 12
    assert cell(table, "Sales by product").look.size == 15
    note = cell(table, "Online sales only.")
    assert [(p.text, p.look and p.look.bold) for p in note.text] == [
        *(("Online sales ", None), ("only", True), (".", None)),
    ]


def test_all_indent_levels():
    data = pd.DataFrame({"name": list("abcdef"), "n": range(6)})
    table = GT(data, rowname_col="name")
    for level in range(6):
        table = table.tab_stub_indent([level], level)
    made = finished(table)
    pads = [row.cells[0].look.pad_left for row in made.body]
    steps = {round(b - a, 6) for a, b in pairwise(pads)}
    assert len(steps) == 1 and steps.pop() > 3


def test_mixed_text_in_one_cell(made):
    label = html(
        "a <i>b</i> <u>c</u> <s>d</s> <span style='color:red;font-family:Georgia;"
        "font-size:20px'>e</span> <a href='https://a.b'>f</a><br>second line"
    )
    table = finished(GT(pd.DataFrame({"x": [1]})).cols_label(x=label))
    text = {p.text.strip(): p for p in table.header[0].cells[0].text}
    assert (text["b"].look.italic, text["c"].look.underline) == (True, True)
    assert text["d"].look.strike
    look = text["e"].look
    assert (look.color, look.size) == ("#FF0000", 15)
    assert look.font in ("Georgia", None)
    assert text["f"].link == "https://a.b"
    lines = readers.pdf_lines(made(tr.Report(GT(DATE).cols_label(x=label)), "pdf"))
    assert lines[0][:2] == ["a b c d e f", "second line"]


DATE = pd.DataFrame({"x": [1]})


def test_a_long_heading_makes_its_columns_wider():
    data = pd.DataFrame({"a": [1], "b": [2]})
    plain_, wide_ = (
        sum(finished(GT(data).tab_spanner(name, ["a", "b"])).widths)
        for name in ("S", "A spanner with a long name")
    )
    assert wide_ > 2 * plain_


def test_turned_text():
    table = GT(SALES).tab_style(
        style.css("writing-mode: sideways-lr"), loc.column_labels(columns="revenue")
    )
    made = finished(table)
    assert cell(made, "revenue").look.rotate == 90
    # The row is as high as the word is long.
    assert made.header[-1].height > 40


def test_a_group_without_a_name_is_a_thin_row():
    source = from_html(
        '<table><tr class="gt_group_heading_row"><th></th></tr><tr><td>a</td></tr>'
        "</table>"
    )
    (table,) = lay_out(source, Settings(columns=(), page=source.page))
    assert (table.body[0].kind, table.body[0].cells[0].look.size) == ("group", 1)


def test_a_cell_over_several_rows_has_its_text_once():
    table = GT(SALES, groupname_col="area").tab_options(row_group_as_column=True)
    first = [(r.cells[0].plain, r.cells[0].rows) for r in finished(table).body]
    assert first == [("North", 2), ("", 0), ("South", 1)]


def test_a_table_without_rows_keeps_its_header():
    made = finished(GT(SALES.head(0)).tab_header("Nothing sold"))
    assert [row[1] for row in rows(made)][:2] == [
        ["Nothing sold"],
        ["area", "product", "units", "revenue"],
    ]


@pytest.mark.parametrize("place", ["left", "right", "center"])
def test_the_place_of_the_table_is_the_same_everywhere(place, made):
    # ``table_margin_*`` is how great_tables puts a table on one side.
    left = "0px" if place == "left" else "auto"
    right = "0px" if place == "right" else "auto"
    report = tr.Report(plain(table_margin_left=left, table_margin_right=right))
    assert f"\\trq{place[0]}" in made(report, "rtf").decode()
    tables = docx.Document(io.BytesIO(made(report, "docx"))).tables
    assert tables[0]._tbl.tblPr.find(qn("w:jc")).get(qn("w:val")) == place
    with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
        page = file.pages[0]
        first = min(line["x0"] for line in page.lines)
        last = max(line["x1"] for line in page.lines)
    free = {"left": first - 72, "right": page.width - 72 - last}
    if place == "center":
        assert free["left"] == pytest.approx(free["right"], abs=1)
    else:
        assert free[place] == pytest.approx(0, abs=1)
    margin = {"left": "0 auto 0 0", "right": "0 0 0 auto", "center": "0 auto"}
    assert f"margin:{margin[place]};" in made(report, "html").decode()


# ---- the files --------------------------------------------------------------


def test_the_files_hold_every_word(sales, made):
    report = tr.Report(sales)
    want = [texts for _, texts in rows(finished(sales))]
    clean = [[c for c in row if c] for row in want]
    raw = made(report, "docx")
    got = [
        [
            "".join(t.text for t in tc.iter(qn("w:t")))
            for tc in line.tc_lst
            if tc.tcPr.vMerge is None or tc.tcPr.vMerge.val == "restart"
        ]
        for line in docx.Document(io.BytesIO(raw)).tables[0]._tbl.tr_lst
    ]
    assert got == want
    read = [[c.strip() for c in r] for r in readers.rtf_rows(made(report, "rtf"))]
    read = [[c for c in row if c] for row in read]
    assert read == clean
    words = [w["text"] for page in readers.pdf_words(made(report, "pdf")) for w in page]
    assert sorted(words) == sorted(" ".join(" ".join(r) for r in want).split())


def test_a_page_of_a_long_table_repeats_title_and_header(made):
    data = pd.DataFrame({"n": range(100)})
    report = tr.Report(GT(data).tab_header("Many numbers").tab_source_note("The end"))
    pages = readers.pdf_lines(made(report, "pdf"))
    assert len(pages) > 2
    assert all(page[:2] == ["Many numbers", "n"] for page in pages)
    assert [page[-1] == "The end" for page in pages] == [False] * (len(pages) - 1) + [
        True
    ]
    # The note is never alone.
    last = finished(GT(data).tab_source_note("The end")).body[-2]
    assert (last.cells[0].plain, last.keep) == ("99", True)


CHART = pd.DataFrame({"name": ["a", "b"], "line": ["1 5 3 8", "2 2 9 1"]})


def test_small_charts_are_pictures_in_every_file(made):
    report = tr.Report(GT(CHART).fmt_nanoplot("line"))
    raw = made(report, "docx")
    parts = zipfile.ZipFile(io.BytesIO(raw)).namelist()
    assert sum(name.startswith("word/media/") for name in parts) == 2
    document = docx.Document(io.BytesIO(raw))
    assert len(document.inline_shapes) == 2
    shape = document.inline_shapes[0]
    text = made(report, "rtf").decode()
    assert text.count("\\pngblip") == 2
    with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
        images = file.pages[0].images
    assert len(images) == 2
    assert images[0]["width"] == pytest.approx(shape.width.pt, abs=0.1)
    wide = int(re.search(r"\\picwgoal(\d+)", text)[1]) / 20
    assert images[0]["width"] == pytest.approx(wide, abs=0.1)
    assert made(report, "html").decode().count("data:image/png;base64,") == 2


def test_the_same_picture_is_stored_once_in_word(made):
    same = CHART.assign(line="1 5 3 8")
    raw = made(tr.Report(GT(same).fmt_nanoplot("line")), "docx")
    parts = zipfile.ZipFile(io.BytesIO(raw)).namelist()
    assert sum(name.startswith("word/media/") for name in parts) == 1
    assert len(docx.Document(io.BytesIO(raw)).inline_shapes) == 2


def test_turned_and_marked_text_in_every_file(made):
    mark = "<mark style='background-color:#FFEE00'>hot</mark> day"
    data = pd.DataFrame({"a": ["x"], "b": ["y"]})
    table = (
        GT(data)
        .cols_label(a=html(mark))
        .tab_style(
            style.css("writing-mode:vertical-rl"), loc.column_labels(columns="b")
        )
        .tab_style(
            style.css("writing-mode:sideways-lr"), loc.body(columns="b", rows=[0])
        )
    )
    report = tr.Report(table)
    word = readers.docx_parts(made(report, "docx"))["word/document.xml"]
    assert re.findall(r'textDirection w:val="(\w+)"', word) == ["tbRl", "btLr"]
    assert 'w:fill="FFEE00"' in word
    text = made(report, "rtf").decode()
    assert "\\cltxtbrl" in text and "\\cltxbtlr" in text
    assert "\\red255\\green238\\blue0" in text and "\\chcbpat" in text
    with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
        page = file.pages[0]
        turned = "".join(c["text"] for c in page.chars if not c["upright"])
        fills = {
            tuple(round(v, 2) for v in r["non_stroking_color"]) for r in page.rects
        }
    assert sorted(turned) == ["b", "y"]
    assert (1, 0.93, 0) in fills


def test_a_table_in_a_notebook(sales):
    seen = tr.Report(sales)._repr_html_()
    assert "Keyboard" in seen and "background-color:#000080" in seen.replace(" ", "")
    # A screen scrolls, so a wide table is as wide as it is.
    wide = pd.DataFrame({f"column number {i}": [10**9] for i in range(30)})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert "column number 29" in tr.Report(GT(wide))._repr_html_()


# ---- our own steps ----------------------------------------------------------


def test_our_notes_above_and_below_those_of_the_table(sales, made):
    report = tr.Report(sales.tab_source_note("Theirs.")).footnote("Ours.")
    report = report.footnote("Last.", position="last")
    report = report.footnote("Source: x", position="first")
    lines = readers.pdf_lines(made(report, "pdf"))[0]
    names = {"Source: x", "Theirs.", "Ours.", "Last."}
    found = [one for one in lines if one in names]
    assert found == ["Source: x", "Theirs.", "Ours.", "Last."]


def test_our_title_notes_and_page(sales, made):
    report = (
        tr.Report(sales)
        .title("Table 1")
        .footnote("Our **own** note.")
        .page(
            orientation="portrait",
            font="Times New Roman",
            font_size=9,
            page_footer={"right": "Page {page} of {npages}"},
        )
    )
    table = saved(report)[0]
    assert (table.page.font, table.page.font_size) == ("Times New Roman", 9)
    # All sizes follow, to half points as Word has them, and so do the paddings.
    assert cell(table, "Sales by product").look.size == 11
    assert cell(table, "120").look.pad_top == 4.5
    lines = readers.pdf_lines(made(report, "pdf"))[0]
    assert lines[0] == "Table 1"
    assert lines[-3:] == [
        "Online sales only.",
        "Our **own** note.",
        "Page 1 of 1",
    ]


def test_a_look_can_be_used_twice(sales):
    first = tr.Report(sales)
    first.title("Other")
    assert saved(first)[0].titles == ()


STEPS = {
    "columns=": lambda t: tr.Report(t, columns={"units": "Units"}),
    "show_n()": lambda t: tr.Report(t).show_n({"units": 3}),
    "groups()": lambda t: tr.Report(t).groups("area"),
    "style()": lambda t: tr.Report(t).style(columns="units", bold=True),
    "spanners()": lambda t: tr.Report(t).spanners({"A": ["units"]}),
    "split_by()": lambda t: tr.Report(t).split_by("area"),
    "footnote() with a place": lambda t: tr.Report(t).footnote("a", columns="units"),
    "page(stripe=)": lambda t: tr.Report(t).page(stripe="gray"),
}


@pytest.mark.parametrize("step", STEPS)
def test_a_step_for_data_frames_says_what_to_do(sales, step):
    with pytest.raises(tr.TabularReportError, match="great_tables") as error:
        STEPS[step](sales)
    assert step in str(error.value)


def test_what_the_report_says_about_itself(sales):
    shown = str(tr.Report(sales).title("Table 1"))
    assert "Table 1" in shown and "Sales by product" in shown and "Mouse" in shown


# ---- too wide ---------------------------------------------------------------


def wide(columns, digits=9):
    data = {"name": ["first", "second"]}
    data |= {f"c{i}": [10**digits] * 2 for i in range(columns)}
    return GT(pd.DataFrame(data), rowname_col="name")


def test_a_table_a_little_too_wide_is_smaller():
    with pytest.warns(tr.TabularReportWarning, match=r"it is \d+% smaller"):
        (table,) = saved(tr.Report(wide(10)))
    assert 8 <= table.page.font_size < 12
    assert sum(table.widths) <= 9 + 1e-6


def test_a_much_wider_table_goes_on_more_pages():
    with pytest.warns(tr.TabularReportWarning, match="on 3 pages, with the first on"):
        tables = saved(tr.Report(wide(30)))
    heads = [[c.plain for c in t.header[-1].cells] for t in tables]
    assert [t.panel for t in tables] == [0, 1, 2]
    assert [h[0] for h in heads] == [""] * 3
    assert [c for h in heads for c in h[1:]] == [f"c{i}" for i in range(30)]
    assert {t.body[0].cells[0].plain for t in tables} == {"first"}
    assert all(sum(t.widths) <= 9 + 1e-6 for t in tables)
    assert tables[0].page.font_size >= 8


def test_pages_that_are_asked_for_give_no_warning():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        tables = saved(tr.Report(wide(4)).page(panels=2))
    assert [len(t.widths) for t in tables] == [3, 3]
    assert tables[0].page.font_size == 12


def test_a_header_over_split_columns_is_on_each_page():
    table = wide(4).tab_spanner("All", ["c0", "c1", "c2", "c3"])
    tables = saved(tr.Report(table).page(panels=2))
    spans = [[(c.plain, c.columns) for c in t.header[0].cells] for t in tables]
    assert spans == [[("", 1), ("All", 2)]] * 2


def test_widths_that_are_set():
    table = plain(table_width="600px").cols_width({"units": "200px"})
    made = finished(table)
    assert sum(made.widths) * 96 == pytest.approx(600, abs=6)
    assert made.widths[2] * 96 == pytest.approx(200, abs=2)
    half = finished(plain(table_width="50%"))
    assert sum(half.widths) == pytest.approx(4.5, abs=0.06)


# ---- what is not kept -------------------------------------------------------


def test_what_is_lost_is_named_once():
    table = GT(SALES).tab_style(
        style.css("letter-spacing: 2px; border-top: 2px groove red"), loc.body()
    )
    with pytest.warns(tr.TabularReportWarning) as seen:
        made = finished(table)
    assert [str(w.message) for w in seen] == [
        "Not kept from the great_tables table: the CSS setting 'letter-spacing: 2px';"
        " a 'groove' line, which is now solid."
    ]
    assert made.body[1].cells[0].look.border_top.style == "solid"


def test_an_interactive_table_is_saved_as_a_plain_one(sales):
    assert rows(finished(sales.opt_interactive())) == rows(finished(sales))
    assert rows(finished(GTI.from_gt(sales))) == rows(finished(sales))


def test_pictures_of_one_cell_stay_side_by_side():
    red = "<svg xmlns='http://www.w3.org/2000/svg' width='20' height='20'/>"
    four = " ".join([red] * 4)
    data = pd.DataFrame({"a": ["word " * 300], "b": ["x"]})
    four = f"<span style='white-space:nowrap'>{four}</span>"
    table = GT(data).fmt(lambda _: four, columns="b")
    # 4 pictures of 15 pt
    assert finished(table).widths[1] * 72 > 60


def test_a_font_of_the_web_is_replaced():
    named = finished(plain(table_font_names=["No Such Font", "Georgia"]))
    assert named.page.font in ("Georgia", "Arial")
    assert finished(plain(table_font_names="No Such Font")).page.font == "Arial"


def test_without_css_inline_the_error_says_what_to_install(sales, monkeypatch):
    monkeypatch.setitem(sys.modules, "css_inline", None)
    with pytest.raises(tr.TabularReportError, match=r"tabular-report\[great-tables\]"):
        tr.Report(sales)


@pytest.mark.parametrize("text", ["<p>no table</p>", "<table></table>"])
def test_html_without_a_table_is_an_error(text):
    with pytest.raises(tr.TabularReportError, match="great_tables"):
        from_html(text)


def test_a_row_that_has_fewer_cells_is_filled_up():
    made = from_html("<table><tr><td>a</td></tr><tr><td>b</td><td>c</td></tr></table>")
    (table,) = lay_out(made, Settings(columns=(), page=made.page))
    assert [len(row.cells) for row in table.body] == [2, 2]


def _grouped(sizes, **options):
    rows = [
        (f"group {g}", f"{g}.{i}", i) for g, n in enumerate(sizes) for i in range(n)
    ]
    data = pd.DataFrame(rows, columns=["g", "x", "n"])
    table = GT(data, rowname_col="x", groupname_col="g").tab_options(**options)
    return table.grand_summary_rows(fns={"All": lambda d: d.sum(numeric_only=True)})


@pytest.mark.parametrize("beside", [False, True])
def test_groups_stay_whole_on_a_page(beside):
    table = _grouped([8] * 9, row_group_as_column=beside)
    page = {"orientation": "landscape", "font_size": 10}
    whole = tr.Report(table).page(keep_together=True, **page)
    body = whole._paged(whole._says)[0].body
    size = 8 if beside else 9  # with its heading
    free = [i for i, row in enumerate(body, 1) if not row.keep]
    assert free[:9] == [size * k for k in range(1, 10)]
    file = io.BytesIO()
    whole.save(file, format="pdf")
    with pdfplumber.open(file) as pdf:
        words = [page.extract_text() for page in pdf.pages]
    assert len(words) > 1
    for text in words:
        found = re.findall(r"\b(\d)\.\d\b", text)
        assert {found.count(g) for g in found} <= {8}
    # Without it, the first page is full and ends inside a group.
    loose = tr.Report(table).page(**page)
    rows = loose._paged(loose._says)[0].body
    if not beside:
        assert not any(row.keep for row in rows[1:8])


def test_a_page_can_end_inside_a_long_group_if_you_say_so():
    report = tr.Report(_grouped([8, 8])).page(
        keep_together=True, keep_rows={"before": 3, "after": 2}
    )
    body = report._paged(report._says)[0].body
    # The heading counts as the first of the three.
    assert [row.keep for row in body[:9]] == [True] * 2 + [False] * 5 + [True, False]


def test_a_great_tables_table_keeps_its_own_groups_only():
    with pytest.raises(tr.TabularReportError, match="keep_together=True"):
        tr.Report(_grouped([2])).page(keep_together="g")
