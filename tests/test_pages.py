"""What stands on which page, and several tables in one file."""

import io
import re

import docx
import pandas as pd
import pdfplumber
import pytest
from great_tables import GT
from readers import docx_parts, docx_rows, pdf_lines, pdf_words

import tabreport as tr


def made(report, kind="pdf"):
    out = io.BytesIO()
    report.save(out, format=kind)
    return out.getvalue()


def both(reports, kind="pdf"):
    out = io.BytesIO()
    tr.save(reports, out, format=kind)
    return out.getvalue()


def rows_by_page(raw, start="row"):
    return [
        [w["text"] for w in words if re.fullmatch(start + r"\d+", w["text"])]
        for words in pdf_words(raw)
    ]


def groups(*sizes):
    names = [name for name, n in zip("ABCDEFGH", sizes, strict=False) for _ in range(n)]
    rows = [f"row{i:03}" for i in range(1, len(names) + 1)]
    return pd.DataFrame({"g": names, "x": rows, "n": range(len(names))})


# ---- rows on a page ---------------------------------------------------------


def test_rows_per_page_counts_again_in_each_section():
    report = tr.Report(groups(5, 3), columns=["g", "x"])
    report = report.split_by("g").page(rows_per_page=2)
    assert [len(p) for p in rows_by_page(made(report))] == [2, 2, 1, 2, 1]
    word = docx.Document(io.BytesIO(made(report, "docx")))
    assert [len(t.rows) for t in word.tables][:2] == [6, 6]
    assert len(word.sections) == 5
    assert made(report, "rtf").count(b"\\sectd") == 5


def test_rows_per_page_prints_the_group_again():
    data = groups(3, 2)
    row = tr.Report(data).groups("g").page(rows_per_page=2)
    pages = pdf_lines(made(row))
    assert [p[1] for p in pages] == ["A", "A", "B"]
    column = tr.Report(data).groups("g", display="column").page(rows_per_page=2)
    assert [p[1].split()[0] for p in pdf_lines(made(column))] == ["A", "A", "B"]


def test_rows_per_page_ends_every_page_with_the_bottom_line():
    report = tr.Report(groups(4), columns=["x"]).page(rows_per_page=2)
    tables = report._paged(report._says)
    assert all(t.body[-1].cells[0].look.border_bottom for t in tables)
    assert [t.panel for t in tables] == [0, 1]


def closing(raw):
    """For each page of a PDF: is there a line just below the last row?"""
    out = []
    with pdfplumber.open(io.BytesIO(raw)) as pdf:
        for page in pdf.pages:
            rows = [w for w in page.extract_words() if w["text"].startswith("row")]
            end = max(word["bottom"] for word in rows)
            out.append(any(-1 < line["top"] - end < 5 for line in page.lines))
    return out


def test_every_page_of_a_long_table_ends_with_the_bottom_line():
    report = tr.Report(groups(60, 30), columns=["x"])
    assert closing(made(report)) == [True] * 3
    assert closing(made(report.groups("g").page(keep_together="g"))) == [True] * 3
    assert closing(made(report.page(lines="none"))) == [False] * 3
    assert (
        closing(made(report.page(footnote_place="table").footnote("N"))) == [True] * 3
    )


def test_a_page_that_ends_at_an_empty_line_has_the_bottom_line_too():
    data = groups(*[7] * 8)
    report = tr.Report(data, columns=["x"]).groups("g")
    assert all(closing(made(report)))


def test_word_draws_the_bottom_line_where_it_ends_a_page():
    """Word does it for a line that belongs to the table and not to its last row."""
    report = tr.Report(groups(90), columns=["x"]).page(lines={"bottom": "1pt red"})
    text = docx_parts(made(report, "docx"))["word/document.xml"]
    line = '<w:bottom w:space="0" w:val="single" w:sz="8" w:color="FF0000"/>'
    assert text.count(f"<w:tblBorders>{line}</w:tblBorders>") == 1

    rtf = made(report, "rtf").decode()
    rows = rtf.split("\\trowd")[1:]
    assert all("\\trbrdrb\\brdrs\\brdrw20" in row for row in rows)
    # "\\brdrnone" would hide the line of the table, "\\brdrtbl" does not.
    assert not any("\\brdrnone" in row for row in rows)

    for kind, sign in (("docx", "tblBorders"), ("rtf", "trbrdr")):
        raw = made(report.page(lines="none"), kind)
        text = docx_parts(raw)["word/document.xml"] if kind == "docx" else raw.decode()
        assert sign not in text


def test_word_has_no_second_line_below_the_notes_of_a_table():
    report = tr.Report(groups(90), columns=["x"]).footnote("Note")
    report = report.page(footnote_place="table")
    last = docx_parts(made(report, "docx"))["word/document.xml"].split("<w:tr>")[-1]
    assert '<w:bottom w:val="nil"/>' in last
    last = made(report, "rtf").decode().split("\\trowd")[-1]
    assert "\\clbrdrb\\brdrnone" in last


def test_rows_per_page_says_that_the_table_goes_on_in_word_too():
    report = tr.Report(groups(4), columns=["x"]).title("T")
    report = report.page(rows_per_page=2, continuation="(continued)")
    assert [r[0] for r in docx_rows(made(report, "docx")) if "T" in r[0]] == [
        "T",
        "T (continued)",
    ]


def test_rows_per_page_moves_a_block_that_stays_together():
    report = tr.Report(groups(3, 3, 3), columns=["x"])
    report = report.page(rows_per_page=4, keep_together="g", keep_rows="all")
    assert [len(p) for p in rows_by_page(made(report))] == [3, 3, 3]
    # A block longer than a page is cut.
    long = tr.Report(groups(2, 9), columns=["x"])
    long = long.page(rows_per_page=4, keep_together="g", keep_rows="all")
    assert [len(p) for p in rows_by_page(made(long))] == [2, 4, 4, 1]


def test_a_screen_has_no_pages():
    report = tr.Report(groups(5), columns=["x"]).page(rows_per_page=2)
    assert made(report, "html").count(b"<table") == 1
    assert report._repr_html_().count("<table") == 1


@pytest.mark.parametrize("bad", [0, -1, 2.5, True, "3"])
def test_rows_per_page_must_be_a_whole_number(bad):
    with pytest.raises(tr.ReportError, match="rows_per_page="):
        tr.Report(groups(2)).page(rows_per_page=bad)


def test_keep_rows_all_breaks_pages_only_between_blocks():
    data = groups(*[9] * 7)
    whole = tr.Report(data, columns=["x"]).page(keep_together="g")
    report = whole.page(keep_rows=(3, 2))
    assert report.page(keep_rows="all")._says == whole._says
    pages = rows_by_page(made(whole))
    assert len(pages) > 1
    assert all(len(page) % 9 == 0 for page in pages)
    # With two numbers, a page can end inside a block.
    assert any(len(page) % 9 for page in rows_by_page(made(report)))
    # Word gets the same rule: only the last row of a block is free.
    free = [i for i, r in enumerate(whole._paged(whole._says)[0].body, 1) if not r.keep]
    assert free == [9, 18, 27, 36, 45, 54, 63]


def test_the_last_row_of_a_block_longer_than_a_page_is_not_alone():
    def pages(size):
        data = groups(size)
        report = tr.Report(data, columns=["x"]).page(keep_together="g")
        found = rows_by_page(made(report))
        assert [row for page in found for row in page] == list(data["x"])
        return [len(page) for page in found]

    full = pages(90)[0]
    assert pages(full) == [full]
    assert pages(full + 1) == [full - 1, 2]
    assert pages(full + 2) == [full, 2]


def test_keep_rows_all_holds_over_empty_lines_and_loses_no_row():
    data = groups(4, 90, 4).assign(part=["p", "q"] * 49)
    report = tr.Report(data, columns=["x"]).groups("part")
    report = report.page(keep_together="g", keep_rows="all")
    found = [row for page in rows_by_page(made(report)) for row in page]
    assert found == list(data["x"])
    body = report._paged(report._says)[0].body
    inside = [r.keep for r in body[:11] if r.kind == "blank"]
    assert inside and all(inside)


def test_keep_rows_takes_two_numbers():
    report = tr.Report(groups(9), columns=["x"]).page(keep_together="g")
    free = report.page(keep_rows=(2, 4))._says
    keep = [r.keep for r in report._paged(free)[0].body]
    assert keep == [True, *[False] * 4, True, True, True, False]
    named = report.page(keep_rows={"after": 4, "before": 2})
    assert named._says == report.page(keep_rows=[2, 4])._says == free
    wrong = ({"before": 3}, {"before": 3, "below": 2}, {"before": 0, "after": 2}, {})
    for bad in (1, (1,), (0, 2), "some", (1.5, 2), *wrong):
        with pytest.raises(tr.ReportError, match="keep_rows="):
            report.page(keep_rows=bad)


# ---- columns on a page ------------------------------------------------------


def test_panels_can_name_the_columns_of_each_page():
    data = pd.DataFrame({k: [k] for k in "abcde"})
    report = tr.Report(data).page(panels=[["b"], ["c", "d", "e"]])
    assert [p[-1] for p in pdf_lines(made(report))] == ["a b", "a c d e"]
    report = report.page(repeat_columns=["a", "b"], panels=[["c", "e"], ["d"]])
    assert [p[-1] for p in pdf_lines(made(report))] == ["a b c e", "a b d"]


@pytest.mark.parametrize(
    ("panels", "says"),
    [
        ([["b"], ["c"]], "'d' is on no page"),
        ([["b", "c"], ["c", "d"]], "'c' is on two pages"),
        ([["a", "b"], ["c", "d"]], "'a' is on every page"),
        ([["b"], []], "empty"),
        ([["b"], ["x"]], "no column 'x'"),
        (["b", "c"], "list of columns for each page"),
        ([], "list of columns for each page"),
    ],
)
def test_panels_lose_no_column(panels, says):
    data = pd.DataFrame({k: [1] for k in "abcd"})
    with pytest.raises(tr.ReportError, match=says):
        made(tr.Report(data).page(panels=panels))


# ---- notes ------------------------------------------------------------------


@pytest.mark.parametrize("styled", [False, True])
def test_notes_can_have_a_page_of_their_own(styled):
    data = groups(3)[["x", "n"]]
    report = tr.Report(GT(data) if styled else data).title("The title")
    report = report.footnote("Short note.")
    report = report.footnote("A long story.", "And more.", own_page=True)
    first, last = pdf_lines(made(report))
    assert "Short note." in first and "A long story." not in first
    assert last == ["The title", "A long story.", "And more."]
    # Word: the notes of the table do not stand on the page of the others.
    word = docx.Document(io.BytesIO(made(report, "docx")))
    feet = [[p.text for p in s.footer.paragraphs if p.text] for s in word.sections]
    # great_tables has its notes in the table.
    assert feet == [[] if styled else ["Short note."], []]
    rtf = made(report, "rtf").decode()
    assert rtf.count("Short note.") == 1 and rtf.count("{\\footer") == 2 * (not styled)
    # A screen has no pages, so there they stand under the table.
    assert made(report, "html").count(b"<table") == 1
    assert "A long story." in made(report, "md").decode()


def test_a_note_with_a_place_has_no_page_of_its_own():
    with pytest.raises(tr.ReportError, match="own_page="):
        tr.Report(groups(2)).footnote("a", columns="x", own_page=True)


def test_each_section_can_have_its_own_note():
    data = groups(2, 2).assign(more=["first", "first", "second", "second"])
    report = tr.Report(data, columns=["g", "x"]).footnote("For all.")
    report = report.split_by("g", note="Group {g}: {more}.")
    pages = pdf_lines(made(report))
    assert [p[-2:] for p in pages] == [
        ["Group A: first.", "For all."],
        ["Group B: second.", "For all."],
    ]
    word = docx.Document(io.BytesIO(made(report, "docx")))
    assert [s.footer.paragraphs[0].text for s in word.sections] == [
        "Group A: first.",
        "Group B: second.",
    ]
    with pytest.raises(tr.ReportError, match="not known here"):
        report.split_by("g", note="{nothing}")


# ---- several tables in one file ---------------------------------------------


def two():
    one = (
        tr.Report(groups(2))
        .title("First")
        .page(page_header={"right": "Page {page} of {npages}"})
    )
    other = (
        tr.Report(groups(60), columns=["x"])
        .title("Next")
        .footnote("Its note.")
        .page(orientation="portrait", font="Arial", font_size=8)
    )
    return one, other


def test_save_puts_several_tables_in_one_file(tmp_path):
    one, other = two()
    other = other.page(page_header={"right": "Page {page} of {npages}"})
    names = [str(tmp_path / f"all.{k}") for k in ("pdf", "docx", "rtf", "html", "md")]
    assert tr.save([one, other], *names) is None
    pages = pdf_lines((tmp_path / "all.pdf").read_bytes())
    count = len(pages)
    assert count >= 2
    assert [p[0] for p in pages] == [f"Page {i + 1} of {count}" for i in range(count)]
    assert [p[1] for p in pages] == ["First", *["Next"] * (count - 1)]
    assert (tmp_path / "all.html").read_text().count("<table") == 2
    text = (tmp_path / "all.md").read_text()
    assert "# First" in text and "# Next" in text


def test_each_table_keeps_its_paper_and_font():
    import pdfplumber

    raw = both(two())
    with pdfplumber.open(io.BytesIO(raw)) as file:
        sizes = [(p.width, p.height) for p in file.pages]
        fonts = [
            {c["fontname"].split("+")[-1][:5] for c in p.chars} for p in file.pages
        ]
    assert sizes[0] == (792, 612) and set(sizes[1:]) == {(612, 792)}
    assert not fonts[0] & fonts[1]

    word = docx.Document(io.BytesIO(both(two(), "docx")))
    first, second = word.sections
    assert first.page_width > first.page_height
    assert second.page_width < second.page_height
    # By its style, so that an empty paragraph is as high as the text of its table.
    styles = [p.style for row in word.tables[1].rows for p in row.cells[0].paragraphs]
    styles += [p.style for p in second.footer.paragraphs]
    for style in styles:
        fonts = [s.font for s in (style, style.base_style) if s.font.name]
        assert (fonts[0].name, fonts[0].size.pt) == ("Arial", 8)
    assert word.tables[0].rows[-1].cells[0].paragraphs[0].style.name == "Normal"
    # Neither table takes the page header or the notes of the other.
    assert "Page" in first.header.tables[0].rows[0].cells[0].text
    assert not second.header.tables
    assert [p.text for p in second.footer.paragraphs] == ["Its note."]
    assert not any(p.text for p in first.footer.paragraphs)

    rtf = both(two(), "rtf").decode()
    start, end = rtf.split("\\sect\n")
    assert "\\fs18" in start and "\\fs16" in end and "\\f2" in end
    assert "Page" in start and "Page" not in end
    assert "{\\header" in end and "{\\footer" in start


def test_rtf_header_and_fonts_belong_to_their_own_table():
    one, other = two()
    # The first table has no header, and the second has one.
    start, end = both([other, one], "rtf").decode().split("\\sect\n")
    assert "{\\header\n\\pard\\plain\\fs16\\par\n}" in start
    assert "NUMPAGES" in end and "NUMPAGES" not in start
    # The font of the file is Courier New. In the table in Arial it must be said.
    styled = other.style(rows={"x": "row001"}, font="Courier New")
    _, end = both([one, styled], "rtf").decode().split("\\sect\n")
    (cell,) = [line for line in end.splitlines() if "row001" in line]
    assert re.search(r"\\f2\\fs16.*\\f0 row001", cell)


def test_one_table_alone_is_the_same_file_as_before():
    one, _ = two()
    for kind in ("pdf", "docx", "rtf", "html", "md"):
        assert both([one], kind) == made(one, kind)


def test_the_parts_of_a_word_file_are_named_once():
    one, other = two()
    parts = docx_parts(both([one, one, other, one], "docx"))
    assert sorted(n for n in parts if re.search(r"/(header|footer)\d", n)) == [
        "word/footer1.xml",
        "word/footer2.xml",
        "word/header1.xml",
        "word/header2.xml",
    ]


@pytest.mark.parametrize("bad", [[], "x", [1], groups(1)])
def test_save_needs_a_list_of_reports(bad):
    with pytest.raises(tr.ReportError, match="list of reports"):
        tr.save(bad, "x.pdf")


# ---- small settings ---------------------------------------------------------


def test_one_line_of_the_title_can_look_different():
    report = tr.Report(groups(1)).title("One", "Two", "Three")
    report = report.style(part="title", rows=[2, 3], bold=False)
    titles = report._paged(report._says)[0].titles
    assert [t.look.bold for t in titles] == [True, False, False]
    notes = tr.Report(groups(1)).footnote("a", "b")
    notes = notes.style(part="footnote", rows=1, italic=True)
    assert [n.look.italic for n in notes._paged(notes._says)[0].notes] == [True, None]
    with pytest.raises(tr.ReportError, match="no line 4"):
        made(report.style(part="title", rows=4, bold=False))
    for bad in ({"g": "A"}, 0, "1", True):
        with pytest.raises(tr.ReportError, match="number of a line"):
            report.style(part="title", rows=bad, bold=False)


def test_wrap_false_keeps_a_column_on_one_line():
    data = pd.DataFrame(
        {"a": ["some words that are long " * 3], "b": ["more words " * 12]}
    )
    report = tr.Report(data).page(font_size=8)
    both_wrap = report._paged(report._says)[0].widths
    one = report.style(columns="a", wrap=False)
    kept = one._paged(one._says)[0].widths
    assert kept[0] > both_wrap[0] and kept[1] < both_wrap[1]
    assert any(data["a"][0].strip() in line for line in pdf_lines(made(one))[0])
    with pytest.raises(tr.ReportError, match="wrap="):
        report.style(columns="a", wrap="no")


def test_the_table_can_stand_at_the_left():
    for data in (groups(2), GT(groups(2))):
        report = tr.Report(data)
        left = report.page(place="left")
        x = [min(w["x0"] for w in pdf_words(made(r))[0]) for r in (report, left)]
        assert x[1] < 80 < x[0]
        assert (
            b'<w:jc w:val="left"/><w:tblBorders'
            in docx_parts(made(left, "docx"))["word/document.xml"].encode()
        )
    with pytest.raises(tr.ReportError, match="place="):
        report.page(place="top")


def test_rows_can_be_higher():
    report = tr.Report(groups(3), columns=["x"]).page(row_height=30)
    tops = [w["top"] for w in pdf_words(made(report))[0] if w["text"].startswith("row")]
    assert tops[1] - tops[0] == pytest.approx(30)
    xml = docx_parts(made(report, "docx"))["word/document.xml"]
    assert xml.count('<w:trHeight w:val="600" w:hRule="atLeast"/>') == 3
    assert made(report, "rtf").count(b"\\trrh600") == 3
    with pytest.raises(tr.ReportError, match="row_height="):
        report.page(row_height=0)


def test_labels_can_come_from_the_data():
    data = groups(1).assign(x="a longer text")
    data.attrs["labels"] = {"x": "Row name", "n": None, "zzz": "Not here"}
    lines = pdf_lines(made(tr.Report(data, columns=["x", "n"])))[0]
    assert lines[0] == "Row name n"
    assert pdf_lines(made(tr.Report(data)))[0][0] == "g Row name n"
    # A label of your own wins.
    own = tr.Report(data, columns={"x": "Mine"})
    assert pdf_lines(made(own))[0][0] == "Mine"


# ---- the text of a border ---------------------------------------------------


@pytest.mark.parametrize(
    ("text", "line"),
    [
        ("1pt", ("solid", 1.0, "#212529")),
        ("dashed", ("dashed", 0.5, "#212529")),
        ("navy", ("solid", 0.5, "#000080")),
        ("navy 2pt", ("solid", 2.0, "#000080")),
        ("1pt solid navy", ("solid", 1.0, "#000080")),
    ],
)
def test_a_border_can_say_one_two_or_three_words_in_any_order(text, line):
    report = tr.Report(groups(1), columns=["x"]).style(border=text)
    found = report._paged(report._says)[0].body[0].cells[0].look.border_left
    assert (found.style, found.width, found.color) == line


@pytest.mark.parametrize("text", ["2px", "1", "thick", "1pt wavy"])
def test_a_wrong_border_says_what_a_border_is(text):
    says = f"style.*border.*{text.split()[-1]}.*'1pt'.*solid.*dashed.*'navy'"
    with pytest.raises(tr.ReportError, match=says):
        tr.Report(groups(1)).style(border=text)


def test_keep_together_true_means_the_groups_of_the_table():
    data = groups(*[7] * 8)
    named = tr.Report(data, columns=["x"]).groups("g").page(keep_together="g")
    short = tr.Report(data, columns=["x"]).groups("g").page(keep_together=True)
    assert made(short) == made(named)
    assert short.page(keep_together=False)._says.keep_together == ()
    with pytest.raises(tr.ReportError, match=r"\.groups\(\)"):
        made(tr.Report(data).page(keep_together=True))


def test_keep_together_true_leaves_blocks_that_have_a_name():
    data = groups(*[7] * 8)
    named = tr.Report(data, columns=["x"]).page(keep_together="g")
    assert made(named.page(keep_together=True)) == made(named)


# ---- the size of the text ---------------------------------------------------


def sizes_of(report, tmp_path):
    """The size of the text in points, in each kind of file and in a notebook."""
    import docx
    import pdfplumber

    names = {kind: tmp_path / f"t.{kind}" for kind in ("pdf", "docx", "rtf", "html")}
    report.save(*names.values())
    with pdfplumber.open(names["pdf"]) as file:
        [pdf] = {round(c["size"], 1) for c in file.pages[0].chars}
    styles = docx.Document(str(names["docx"])).styles.element.xml
    [word] = {int(n) / 2 for n in re.findall(r'<w:sz w:val="(\d+)"', styles)}
    [rtf] = {int(n) / 2 for n in re.findall(r"\\fs(\d+)\\q", names["rtf"].read_text())}
    [html], [view] = (
        {float(n) for n in re.findall(r"font-size:([\d.]+)pt", text)}
        for text in (names["html"].read_text(), report._repr_html_())
    )
    return {"pdf": pdf, "docx": word, "rtf": rtf, "html": html, "view": view}


def test_text_has_9_points_in_files_and_10_on_a_screen(tmp_path):
    files = ("pdf", "docx", "rtf")
    report = tr.Report(groups(2)).title("T").footnote("N")
    usual = dict.fromkeys(files, 9) | {"html": 10, "view": 10}
    assert sizes_of(report, tmp_path) == usual
    # Another setting of the page does not change it.
    assert sizes_of(report.page(margins=0.5), tmp_path) == usual
    # A size that you set counts everywhere, also if it is the usual one.
    for size in (8, 9, 10):
        ours = sizes_of(report.page(font_size=size), tmp_path)
        assert set(ours.values()) == {size}


def test_the_usual_size_set_for_a_part_counts():
    parts = [tr.Report(groups(2)).page(font_size=n) for n in (9, 7)]
    assert tr.one_page(parts)._says.page.font_size == 9
    assert tr.one_page(parts[::-1])._says.page.font_size == 7


def test_quarto_gets_the_size_of_files_for_a_pdf(monkeypatch):
    from tabreport import _report

    monkeypatch.setattr(_report, "quarto_target", lambda: "typst")
    assert "font-size:9pt" in tr.Report(groups(2))._repr_html_()


# ---- the font of a screen ---------------------------------------------------

NUMBERS = pd.DataFrame(
    {"row": ["n", "Mean (SD)", "F"], "a": ["86", "75.2 (8.59)", "3"]}
)


def test_a_screen_has_the_font_of_the_computer(tmp_path):
    report = tr.Report(NUMBERS).show_n({"a": 86})
    report.save(tmp_path / "t.html", tmp_path / "t.docx")
    for text in (report._repr_html_(), (tmp_path / "t.html").read_text("utf-8")):
        assert "Courier" not in text
        for name in ("-apple-system", "'Segoe UI'", "Ubuntu", "Arial,sans-serif"):
            assert name in text  # a Mac, Windows, Linux, and all others
    import docx

    styles = docx.Document(str(tmp_path / "t.docx")).styles.element.xml
    assert "Courier New" in styles and "apple" not in styles


def test_a_font_that_you_set_counts_on_a_screen_too():
    for font in ("Arial", "Courier New"):  # also if it is the usual one of files
        report = tr.Report(NUMBERS).page(font=font)
        for one in (report, tr.one_page([report, tr.Report(NUMBERS)])):
            text = one._repr_html_()
            assert font in text and "apple" not in text


def test_numbers_line_up_in_the_font_of_a_screen():
    text = tr.Report(NUMBERS).show_n({"a": 86})._repr_html_()
    assert "font-variant-numeric:tabular-nums" in text
    digit = "\u2007"  # as wide as a digit in every font
    assert f">{digit}3" in text  # below the 6 of 86
    assert "font-variant-numeric" not in (
        tr.Report(NUMBERS).page(font="Courier New")._repr_html_()
    )
    # Plain text is lined up by counting letters.
    assert digit not in str(tr.Report(NUMBERS).show_n({"a": 86}))


def test_all_numbers_of_a_column_start_at_one_place_on_a_screen():

    values = ["86", "75.2 (8.59)", "53 (61.6%)", ""]
    report = tr.Report(pd.DataFrame({"x": list("abcd"), "a": values}))
    report = report.show_n({"a": 86})
    rooms = re.findall(
        r"display:inline-block;min-width:([0-9.]+)ch", report._repr_html_()
    )
    # Centered texts of different widths would push their first numbers apart.
    assert len(rooms) == 3 and len({*rooms}) == 1
    assert 8 < float(rooms[0]) < 11
    # A row with a side of its own has no part in it, and Courier New needs no help.
    own = report.style(
        rows=lambda d: d["x"] == "a", columns="a", align="left"
    )._repr_html_()
    assert own.count("min-width") == 2
    assert "min-width" not in report.page(font="Courier New")._repr_html_()


def test_a_screen_has_room_for_the_widest_system_font():
    from tabreport._measure import SYSTEM, em

    # San Francisco draws "75.2 (8.59)" 13 percent wider than Arial does.
    assert em("75.2 (8.59)", SYSTEM) >= 1.13 * em("75.2 (8.59)", "Arial")


def test_a_row_is_as_high_as_its_text_in_every_format():
    # Word files had 10.2 pt for a row of 9 pt, PDF and RTF 11.8 pt: a table that
    # filled one page in Word went over two in the PDF.
    report = tr.Report(groups(40), columns=["x"])
    for font, high in (("Courier New", 1.1328), ("Arial", 1.1499)):
        for size in (8, 9, 10):
            page = report.page(font=font, font_size=size)
            words = pdf_words(made(page))[0]
            tops = [w["top"] for w in words if w["text"].startswith("row")]
            assert tops[1] - tops[0] == pytest.approx(high * size, abs=0.05)
            assert b"\\trrh" not in made(page, "rtf")
            assert "trHeight" not in docx_parts(made(page, "docx"))["word/document.xml"]


def test_a_set_row_height_includes_the_padding():
    # Word adds the padding of the cells to the height that a file gives.
    report = tr.Report(groups(40), columns=["x"]).page(row_height=20)
    padded = report.style(padding={"top": 3, "bottom": 4})
    for one in (report, padded):
        words = pdf_words(made(one))[0]
        tops = [w["top"] for w in words if w["text"].startswith("row")]
        assert tops[1] - tops[0] == pytest.approx(20, abs=0.05)
    # 1 pt of the bottom padding belongs to the paragraph.
    for one, high in ((report, 400), (padded, 400 - 60 - 60)):
        assert f"\\trrh{high}\\" in made(one, "rtf").decode("ascii")
        xml = docx_parts(made(one, "docx"))["word/document.xml"]
        assert f'<w:trHeight w:val="{high}"' in xml
    low = report.page(row_height=6).style(padding=5)
    assert "\\trrh" not in made(low, "rtf").decode("ascii")
    assert "trHeight" not in docx_parts(made(low, "docx"))["word/document.xml"]


def test_the_padding_of_one_cell_counts_for_its_row():
    # Word gives every cell of a row the most space above and below of any of them.
    long = "a longer text that needs more than one line"
    data = pd.DataFrame({"a": ["row1", "row2"], "b": "x", "c": long})
    report = tr.Report(data).style(columns="c", width=1)

    def tops(one):
        words = pdf_words(made(one))[0]
        return {w["text"]: w["top"] for w in reversed(words)}

    plain = tops(report)
    padded = tops(report.style(columns="b", padding={"top": 8, "bottom": 4}))
    first = padded["row1"]
    # The line below the header, 0.5 pt, runs into the 8.
    assert first == pytest.approx(plain["row1"] + 7.5, abs=0.05)
    assert padded["x"] == pytest.approx(first, abs=0.05)
    assert padded["longer"] == pytest.approx(first, abs=0.05)
    # 1 pt of the 4 stands below the text of the padded cell alone, as in Word.
    high = plain["row2"] - plain["row1"]
    assert padded["row2"] - first == pytest.approx(high + 8 + 3, abs=0.05)


def test_no_row_runs_over_two_pages_in_rtf():
    # Word put the first line of a long text on one page and the rest on the next.
    text = made(tr.Report(groups(40), columns=["x"]), "rtf").decode("ascii")
    rows = re.findall(r"\\trowd.*", text)
    assert len(rows) > 40
    assert all("\\trkeep" in row for row in rows)


def test_word_breaks_the_lines_of_an_rtf_file_where_the_others_do():
    # Without it Word squeezes the spaces, and a line takes one word more.
    text = made(tr.Report(groups(3), columns=["x"]), "rtf").decode("ascii")
    assert text.count("\\jexpand") == 1


def test_the_line_after_a_table_starts_no_empty_page():
    # Word needs a line after a table. As high as a row, it went to a page of its own
    # when the table filled the last one.
    report = tr.Report(groups(3), columns=["x"])
    both_ = [report, report]
    xml = docx_parts(both(both_, "docx"))["word/document.xml"]
    after = re.findall(r"</w:tbl><w:p><w:pPr>(.*?)</w:pPr></w:p>", xml)
    assert len(after) == 2
    assert all('<w:spacing w:line="20" w:lineRule="exact"/>' in p for p in after)
    text = both(both_, "rtf").decode("ascii")
    ends = re.findall(r"\\row\n(\\pard.*)", text)
    assert ends == [r"\pard\plain\sl-20\slmult0\fs2\par"] * 2


@pytest.mark.parametrize("full", [True, False])
def test_a_word_has_a_little_more_room_than_it_needs(full):
    # Word broke "Treatment" as "Treatmen" and "t" beside a column that wraps.
    data = pd.DataFrame({"a": ["x"], "b": ["Treatment"], "long": ["many words " * 20]})
    xml = docx_parts(made(tr.Report(data).page(full_width=full), "docx"))
    grid = re.findall(r'<w:gridCol w:w="(\d+)"', xml["word/document.xml"])
    # Nine letters of 5.4 pt, the space at both sides, and 1 pt.
    assert int(grid[1]) == pytest.approx(20 * (9 * 5.4 + 10.8 + 1), abs=2)


def test_a_line_between_rows_takes_its_width_from_the_page():
    # Word makes a table higher by the width of each line, and the PDF did not.
    report = tr.Report(groups(40), columns=["x"])

    def tops(one):
        words = pdf_words(made(one))[0]
        return [w["top"] for w in words if w["text"].startswith("row")]

    plain = tops(report)
    lines = tops(report.style(border_bottom="3pt solid"))
    high = plain[1] - plain[0]
    assert lines[1] - lines[0] == pytest.approx(high + 3, abs=0.05)
    assert len(lines) < len(plain)


def test_a_thick_line_below_the_header_moves_the_rows_down():
    report = tr.Report(groups(3), columns=["x"])
    thick = report.style(part="header", border_bottom="3pt solid")
    first = [
        next(w["top"] for w in pdf_words(made(one))[0] if w["text"].startswith("row"))
        for one in (report, thick)
    ]
    assert first[1] - first[0] == pytest.approx(2.5, abs=0.05)


def test_the_line_above_the_notes_is_no_empty_line_in_word():
    # Word drew the line as a row as high as a line of text.
    report = tr.Report(groups(3), columns=["x"]).footnote("A note.")
    report = report.style(part="footnote", border_top="1pt solid")
    parts = docx_parts(made(report, "docx"))
    foot = next(parts[name] for name in parts if "footer" in name)
    row = re.search(r"</w:tcPr>(.*?)</w:tc>", foot)[1]
    assert '<w:spacing w:line="60" w:lineRule="exact"/>' in row
    text = made(report, "rtf").decode("ascii")
    assert "\\intbl\\sl-60\\slmult0" in text


def test_the_line_below_the_header_runs_into_the_space_above_the_first_row():
    # In Word it does, so that the PDF gives this space only once.
    report = tr.Report(groups(3), columns=["x"]).style(padding={"top": 4})
    thick = report.style(part="header", border_bottom="3pt solid")
    first = [
        next(w["top"] for w in pdf_words(made(one))[0] if w["text"].startswith("row"))
        for one in (report, thick)
    ]
    assert first[1] == pytest.approx(first[0], abs=0.05)
