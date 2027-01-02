"""What stands on which page, and several tables in one file."""

import io
import re
from itertools import pairwise

import docx
import pandas as pd
import pdfplumber
import pytest
from great_tables import GT
from readers import docx_parts, pdf_lines, pdf_words
from seen import pages, table_of

import tabreport as tr
from tabreport._formats import above


def made(report, kind="pdf"):
    out = io.BytesIO()
    report.save(out, format=kind)
    return out.getvalue()


def both(reports, kind="pdf"):
    return made(tr.Report(list(reports)), kind)


def rows_by_page(raw, start="row"):
    return [
        [w["text"] for w in words if re.fullmatch(start + r"\d+", w["text"])]
        for words in pdf_words(raw)
    ]


def groups(*sizes):
    names = [name for name, n in zip("ABCDEFGH", sizes, strict=False) for _ in range(n)]
    rows = [f"row{i:03}" for i in range(1, len(names) + 1)]
    return pd.DataFrame({"g": names, "x": rows, "n": range(len(names))})


def rows_of(data):
    """Only the column with the names of the rows."""
    return tr.Report(data, columns=["x"]).column_headers({"x": "x"})


# ---- rows on a page ---------------------------------------------------------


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
    report = rows_of(groups(60, 30))
    assert closing(made(report)) == [True] * 3
    assert closing(made(report.add_footnote("N"))) == [True] * 3
    assert closing(made(report.borders(visible=False))) == [False] * 3
    kept = tr.Report(groups(60, 30), row_groups="g").page_breaks(keep_together=True)
    assert closing(made(kept)) == [True] * 3


def test_a_page_that_ends_at_an_empty_line_has_the_bottom_line_too():
    report = tr.Report(groups(*[7] * 8), row_groups="g")
    assert all(closing(made(report)))


def test_word_draws_the_bottom_line_where_it_ends_a_page():
    """Word does it for a line that belongs to the table and not to its last row."""
    report = rows_of(groups(90)).borders("below table", linewidth=1, color="red")
    text = docx_parts(made(report, "docx"))["word/document.xml"]
    line = '<w:bottom w:space="0" w:val="single" w:sz="8" w:color="FF0000"/>'
    assert text.count(f"<w:tblBorders>{line}</w:tblBorders>") == 1

    rtf = made(report, "rtf").decode()
    rows = rtf.split("\\trowd")[1:]
    assert all("\\trbrdrb\\brdrs\\brdrw20" in row for row in rows)
    # "\\brdrnone" would hide the line of the table, "\\brdrtbl" does not.
    assert not any("\\brdrnone" in row for row in rows)

    for kind, sign in (("docx", "tblBorders"), ("rtf", "trbrdr")):
        raw = made(report.borders(visible=False), kind)
        text = docx_parts(raw)["word/document.xml"] if kind == "docx" else raw.decode()
        assert sign not in text


def rows_together(report):
    """The rows of the data that stay on the page of the next row."""
    return [row.keep for row in table_of(report).body if row.kind == "body"]


def test_no_row_of_a_longer_block_stands_alone_on_a_page():
    for before in range(40, 52):
        data = groups(before, 12, 5)
        found = rows_by_page(made(tr.Report(data, row_groups="g")))
        assert [row for page in found for row in page] == list(data["x"])
        name = dict(zip(data["x"], data["g"], strict=True))
        for end, start in pairwise(found):
            if name[end[-1]] == name[start[0]]:
                assert (
                    name[end[-2]] == name[end[-1]] and name[start[1]] == name[start[0]]
                )


def test_the_ends_of_a_block_of_four_rows_or_more_stay_together():
    data = groups(3, 4, 5)
    sections = tr.Report(data, row_groups="g")
    of_five = [True, False, False, True, False]
    assert rows_together(sections) == [False] * 3 + [True, False, True, False] + of_five
    # Four rows below a row label. It never stands alone itself.
    below = pd.DataFrame(
        {"x": ["a", *"bcde", "f"], "n": range(6), "deep": [0, *[1] * 4, 0]}
    )
    nested = tr.Report(below, row_labels="x", indent="deep")
    assert rows_together(nested) == [True, True, False, True, False, False]
    assert rows_together(tr.Report(data)) == [False] * 12


def test_the_last_row_of_a_block_longer_than_a_page_is_not_alone():
    def pages(size):
        data = groups(size)
        report = rows_of(data).page_breaks(keep_together="g")
        found = rows_by_page(made(report))
        assert [row for page in found for row in page] == list(data["x"])
        return [len(page) for page in found]

    full = pages(90)[0]
    assert pages(full) == [full]
    assert pages(full + 1) == [full - 1, 2]
    assert pages(full + 2) == [full, 2]


def test_a_block_holds_over_empty_lines_and_loses_no_row():
    data = groups(4, 90, 4).assign(part=["p", "q"] * 49)
    report = rows_of(data).blank_lines(after="part").page_breaks(keep_together="g")
    found = [row for page in rows_by_page(made(report)) for row in page]
    assert found == list(data["x"])
    body = table_of(report).body
    inside = [r.keep for r in body[:11] if r.kind == "blank"]
    # Between two blocks a page can end.
    assert inside == [True, True, True, False, True]


# ---- several tables in one file ---------------------------------------------


def two():
    one = (
        tr.Report(groups(2)).title("First").page_header(right="Page {page} of {pages}")
    )
    other = (
        rows_of(groups(60))
        .title("Next")
        .add_footnote("Its note.")
        .page(orientation="portrait", fontsize=8)
        .theme(tr.Theme().font("Arial"))
    )
    return one, other


def test_a_list_puts_several_tables_in_one_file(tmp_path):
    one, other = two()
    other = other.page_header(right="Page {page} of {pages}")
    names = [str(tmp_path / f"all.{k}") for k in ("pdf", "docx", "rtf", "html", "md")]
    report = tr.Report([one, other])
    assert report.save(*names) is report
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
    _, end = both([one, other], "rtf").decode().split("\\sect\n")
    (cell,) = [line for line in end.splitlines() if "row001" in line]
    assert "\\f2\\fs16" in cell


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


@pytest.mark.parametrize(
    ("bad", "message"),
    [([], "empty"), ([1], "int"), ([groups(1), "t.pdf"], "t.pdf")],
)
def test_wrong_lists(bad, message):
    with pytest.raises(tr.ReportError, match=message):
        pages(tr.Report(bad))


# ---- small settings ---------------------------------------------------------


def test_wrap_false_keeps_a_column_on_one_line():
    data = pd.DataFrame(
        {"a": ["some words that are long " * 3], "b": ["more words " * 12]}
    )
    report = tr.Report(data).page(fontsize=8)
    both_wrap = table_of(report).widths
    one = report.cells(columns="a", wrap=False)
    kept = table_of(one).widths
    assert kept[0] > both_wrap[0] and kept[1] < both_wrap[1]
    assert any(data["a"][0].strip() in line for line in pdf_lines(made(one))[0])
    with pytest.raises(tr.ReportError, match="wrap="):
        report.cells(columns="a", wrap="no")


def test_the_table_can_stand_at_the_left():
    for data in (groups(2), GT(groups(2))):
        report = tr.Report(data)
        left = report.page(align="left")
        x = [min(w["x0"] for w in pdf_words(made(r))[0]) for r in (report, left)]
        assert x[1] < 80 < x[0]
        assert (
            b'<w:jc w:val="left"/><w:tblBorders'
            in docx_parts(made(left, "docx"))["word/document.xml"].encode()
        )
    with pytest.raises(tr.ReportError, match="align="):
        report.page(align="top")


def test_labels_can_come_from_the_data():
    data = groups(1).assign(x="a longer text")
    data.attrs["labels"] = {"x": "Row name", "n": None, "zzz": "Not here"}
    assert pdf_lines(made(tr.Report(data)))[0][0] == "g Row name n"
    # A label of your own wins.
    own = tr.Report(data, columns=["x"]).column_headers({"x": "Mine"})
    assert pdf_lines(made(own))[0][0] == "Mine"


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
    report = tr.Report(groups(2)).title("T").add_footnote("N")
    usual = dict.fromkeys(files, 9) | {"html": 10, "view": 10}
    assert sizes_of(report, tmp_path) == usual
    # Another setting of the page does not change it.
    assert sizes_of(report.page(margins=0.5), tmp_path) == usual
    # A size that you set counts everywhere, also if it is the usual one.
    for size in (8, 9, 10):
        ours = sizes_of(report.page(fontsize=size), tmp_path)
        assert set(ours.values()) == {size}


def test_the_usual_size_set_for_a_part_counts():
    parts = [tr.Report(groups(2)).page(fontsize=n) for n in (9, 7)]
    assert tr.one_page(parts)._ready()[0].says.page.font_size == 9
    assert tr.one_page(parts[::-1])._ready()[0].says.page.font_size == 7


def test_quarto_gets_the_size_of_files_for_a_pdf(monkeypatch):
    from tabreport import _report

    monkeypatch.setattr(_report, "quarto_target", lambda: "typst")
    assert "font-size:9pt" in tr.Report(groups(2))._repr_html_()


# ---- the font of a screen ---------------------------------------------------

NUMBERS = pd.DataFrame(
    {"row": ["n", "Mean (SD)", "F"], "a": ["86", "75.2 (8.59)", "3"]}
)


def counted():
    report = tr.Report(NUMBERS, row_labels="row")
    return report.column_headers({"a": "a"}, n={"a": 86})


def in_font(report, name):
    return report.theme(tr.Theme().font(name))


def test_a_screen_has_the_font_of_the_computer(tmp_path):
    report = counted()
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
        report = in_font(tr.Report(NUMBERS), font)
        for one in (report, tr.one_page([report, tr.Report(NUMBERS)])):
            text = one._repr_html_()
            assert font in text and "apple" not in text


def test_numbers_line_up_in_the_font_of_a_screen():
    text = counted()._repr_html_()
    assert "font-variant-numeric:tabular-nums" in text
    digit = "\u2007"  # as wide as a digit in every font
    assert f">{digit}3" in text  # below the 6 of 86
    assert "font-variant-numeric" not in (
        in_font(tr.Report(NUMBERS), "Courier New")._repr_html_()
    )
    # Plain text is lined up by counting letters.
    assert digit not in str(counted())


def test_all_numbers_of_a_column_start_at_one_place_on_a_screen():

    values = ["86", "75.2 (8.59)", "53 (61.6%)", ""]
    report = tr.Report(pd.DataFrame({"x": list("abcd"), "a": values}), row_labels="x")
    report = report.column_headers({"a": "a"}, n={"a": 86})
    rooms = re.findall(
        r"display:inline-block;min-width:([0-9.]+)ch", report._repr_html_()
    )
    # Centered texts of different widths would push their first numbers apart.
    assert len(rooms) == 3 and len({*rooms}) == 1
    assert 8 < float(rooms[0]) < 11
    # A row with a side of its own has no part in it, and Courier New needs no help.
    own = report.cells(rows={"x": "a"}, columns="a", align="left")._repr_html_()
    assert own.count("min-width") == 2
    assert "min-width" not in in_font(report, "Courier New")._repr_html_()


def test_a_screen_has_room_for_the_widest_system_font():
    from tabreport._measure import SYSTEM, em

    # San Francisco draws "75.2 (8.59)" 13 percent wider than Arial does.
    assert em("75.2 (8.59)", SYSTEM) >= 1.13 * em("75.2 (8.59)", "Arial")


def test_a_row_is_as_high_as_its_text_in_every_format():
    # Word files had 10.2 pt for a row of 9 pt, PDF and RTF 11.8 pt: a table that
    # filled one page in Word went over two in the PDF.
    report = rows_of(groups(40))
    for font, high in (("Courier New", 1.1328), ("Arial", 1.1499)):
        for size in (8, 9, 10):
            page = in_font(report, font).page(fontsize=size)
            words = pdf_words(made(page))[0]
            tops = [w["top"] for w in words if w["text"].startswith("row")]
            assert tops[1] - tops[0] == pytest.approx(high * size, abs=0.05)
            assert b"\\trrh" not in made(page, "rtf")
            assert "trHeight" not in docx_parts(made(page, "docx"))["word/document.xml"]


@pytest.mark.parametrize("lines", [0, 1, 2])
def test_the_page_footer_ends_at_the_bottom_margin(lines):
    # R puts it into the margin, so the comparison with R leaves this number out.
    report = rows_of(groups(4))
    if lines:
        report = report.page_footer(left="\n".join(["Study", "Draft"][:lines]))
    rtf = made(report, "rtf").decode("ascii")
    word = docx_parts(made(report, "docx"))["word/document.xml"]
    assert "\\margb1440" in rtf
    assert set(re.findall(r"\\footery(\d+)", rtf)) <= {"1440"}
    assert ("\\footery" in rtf) is bool(lines)
    assert set(re.findall(r'w:(?:footer|bottom)="(\d+)"', word)) == {"1440"}


def test_no_row_runs_over_two_pages_in_rtf():
    # Word put the first line of a long text on one page and the rest on the next.
    text = made(rows_of(groups(40)), "rtf").decode("ascii")
    rows = re.findall(r"\\trowd.*", text)
    assert len(rows) > 40
    assert all("\\trkeep" in row for row in rows)


def test_word_breaks_the_lines_of_an_rtf_file_where_the_others_do():
    # Without it Word squeezes the spaces, and a line takes one word more.
    text = made(rows_of(groups(3)), "rtf").decode("ascii")
    assert text.count("\\jexpand") == 1


def test_the_line_after_a_table_starts_no_empty_page():
    # Word needs a line after a table. As high as a row, it went to a page of its own
    # when the table filled the last one.
    report = rows_of(groups(3))
    both_ = [report, report]
    xml = docx_parts(both(both_, "docx"))["word/document.xml"]
    after = re.findall(r"</w:tbl><w:p><w:pPr>(.*?)</w:pPr></w:p>", xml)
    assert len(after) == 2
    assert all('<w:spacing w:line="20" w:lineRule="exact"/>' in p for p in after)
    text = both(both_, "rtf").decode("ascii")
    ends = re.findall(r"\\row\n(\\pard.*)", text)
    assert ends == [r"\pard\plain\sl-1\slmult0\fs2\par"] * 2


@pytest.mark.parametrize("full", [True, False])
def test_a_word_has_a_little_more_room_than_it_needs(full):
    # Word broke "Treatment" as "Treatmen" and "t" beside a column that wraps.
    data = pd.DataFrame({"a": ["x"], "b": ["Treatment"], "long": ["many words " * 20]})
    report = tr.Report(data)
    report = report.page(width="100%") if full else report
    xml = docx_parts(made(report, "docx"))
    grid = re.findall(r'<w:gridCol w:w="(\d+)"', xml["word/document.xml"])
    # Nine letters of 5.4 pt, the space at both sides, and 1 pt.
    assert int(grid[1]) == pytest.approx(20 * (9 * 5.4 + 10.8 + 1), abs=2)


def test_a_line_between_rows_takes_its_width_from_the_page():
    # Word makes a table higher by the width of each line, and the PDF did not.
    report = rows_of(groups(40))

    def tops(one):
        words = pdf_words(made(one))[0]
        return [w["top"] for w in words if w["text"].startswith("row")]

    plain = tops(report)
    lines = tops(report.borders("between rows", linewidth=3))
    high = plain[1] - plain[0]
    assert lines[1] - lines[0] == pytest.approx(high + 3, abs=0.05)
    assert len(lines) < len(plain)


def test_a_thick_line_below_the_header_moves_the_rows_down():
    report = rows_of(groups(3))
    thick = report.borders("below column headers", linewidth=3)
    first = [
        next(w["top"] for w in pdf_words(made(one))[0] if w["text"].startswith("row"))
        for one in (report, thick)
    ]
    assert first[1] - first[0] == pytest.approx(2.5, abs=0.05)


def test_the_line_above_the_notes_is_no_empty_line_in_word():
    # Word drew the line as a row as high as a line of text.
    report = rows_of(groups(3)).add_footnote("A note.")
    report = report.borders("above footnotes", linewidth=1)
    parts = docx_parts(made(report, "docx"))
    foot = next(parts[name] for name in parts if "footer" in name)
    row = re.search(r"</w:tcPr>(.*?)</w:tc>", foot)[1]
    assert '<w:spacing w:line="60" w:lineRule="exact"/>' in row
    text = made(report, "rtf").decode("ascii")
    assert "\\intbl\\sl-60\\slmult0" in text


@pytest.mark.parametrize("sides", [("left",), ("right",), ("left", "right"), ()])
def test_the_centre_of_a_page_header_is_the_middle_of_the_page(sides) -> None:
    words = dict.fromkeys(sides, "Study")
    report = tr.Report(pd.DataFrame({"a": ["x"], "b": ["1"]}))
    band = table_of(report.page_header(center="Draft", **words)).page_header[0]
    places = [align for align, _ in band.slots]
    assert len(places) in (1, 3)
    assert places[len(places) // 2] == "center"


def test_an_unknown_label_of_n_lists_only_labels_with_a_text() -> None:
    data = tr.data.demographics().head(5)
    report = tr.Report(
        data, row_labels="stat_label", columns=["placebo", "drug_50"]
    ).column_headers(
        {"placebo": "Placebo", "drug_50": "Drug 50"},
        n={"Placebo": 86, "Drug 50": 96, "X": 1},
    )
    with pytest.raises(tr.ReportError) as told:
        report._repr_html_()
    assert "''" not in str(told.value)


def test_a_note_without_a_mark_prints_the_value_of_the_page():
    data = pd.DataFrame({"SEX": ["F", "M"], "row": ["a", "b"], "x": ["1", "2"]})
    report = tr.Report(data, row_labels="row", pages="SEX").add_footnote("Only {SEX}.")
    notes = [table.notes[0].text[0].text for table in pages(report)]
    assert notes == ["Only F.", "Only M."]
    assert "{SEX}" in (tr.Report.add_footnote.__doc__ or "")


def test_one_empty_line_stands_between_the_title_and_the_label_of_the_page():
    def printed(report):
        rows = [getattr(x, "cells", [x])[0] for x in above(table_of(report))]
        return ["".join(piece.text for piece in row.text) for row in rows]

    data = pd.DataFrame({"sex": ["F", "M"], "term": ["Rash", "Rash"], "n": ["1", "2"]})
    report = tr.Report(data, row_labels="term", pages="sex")
    titled = printed(report.title("Table 1", "Safety population"))
    assert titled == ["", "Table 1", "Safety population", "", "sex: F", ""]
    # Each of them alone keeps its empty lines.
    assert printed(report) == ["", "sex: F", ""]
    assert printed(tr.Report(data).title("Table 1")) == ["", "Table 1", ""]


def test_a_page_header_of_two_lines_starts_as_high_as_in_rtf():
    """In Word it started a line lower, and the table had room for fewer rows."""
    report = rows_of(groups(3)).page_header(left=["A", "B"])
    xml = docx_parts(made(report, "docx"))["word/document.xml"]
    text = made(report, "rtf").decode("ascii")
    (word,) = set(re.findall(r'w:header="(\d+)"', xml))
    assert re.findall(r"\\headery(\d+)", text) == [word]
