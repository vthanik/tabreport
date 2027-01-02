"""Word and RTF files: a new page prints again what stands once for its group.

Nobody can ask Word here. So ``word_height`` counts from the file alone how high each
page is, with no code of the package.
"""

import re

import pandas as pd
import pytest
from great_tables import GT
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st
from readers import docx_parts, rtf_rows
from seen import pages as pages_of_file
from seen import table_of
from test_repeat import MORE, WAYS, by_indent, by_sections, listing, nested, small
from word_height import W, WordFile, rows_of

import tabreport as tr
from tabreport._formats import docx, pdf_fonts, rtf
from tabreport._formats.pdf_layout import Word, lay_out

NEXT = "<w:pageBreakBefore/>"


def sheets(raw):
    """The rows of each page of a Word file, without empty ones."""
    return [
        [row for row in rows_of(table) if any(row)]
        for _, _, table in WordFile(raw).pages()
    ]


def rtf_sheets(raw):
    """The same for RTF, where a word says which rows are titles and column headers."""
    raw = re.sub(rb"\\trowd\\trhdr.*?\\row\n", b"", raw, flags=re.DOTALL)
    out = []
    for page in re.split(rb"\\pagebb|\\sect\n", raw):
        rows = [[" ".join(c.split()) for c in row] for row in rtf_rows(page)]
        out.append([row for row in rows if any(row)])
    return out


def drawn(report):
    """The rows of each page of the PDF."""
    return [
        [
            [" ".join(cell.plain.split()) for cell in band.row.cells]
            for band in page
            if not band.blank
        ]
        for page in lay_out(table_of(report)).pages
    ]


def fits(raw):
    """How much of each page is free. Less than 0: Word would add a page.

    A page with a row that Word may divide is left out: it must be full, but for the
    last one, where nothing follows.
    """
    out = []
    pages = list(WordFile(raw).pages())
    for number, (free, high, table) in enumerate(pages, 1):
        if divided(table):
            assert high > free - 5 or (number == len(pages) and high <= free)
        else:
            out.append(free - high)
    return out


def divided(table):
    """Does it have a row that Word may divide?"""
    return any(
        row.find(f"{W}trPr/{W}cantSplit") is None
        and row.find(f"{W}trPr/{W}tblHeader") is None
        for row in table.findall(W + "tr")
    )


def long(rows=130, each=7):
    """Each subject has some rows, and prints its name once."""
    return pd.DataFrame(
        {
            "id": [f"S-{i // each:03}" for i in range(rows)],
            "term": [f"term {i}" for i in range(rows)],
        }
    )


def subjects(data=None, **words):
    report = tr.Report(
        long() if data is None else data, row_groups="id", layout="tabular"
    )
    report = report.blank_lines(visible=False)
    report = report.title("Listing 1", "Terms")
    return report.page(**words) if words else report


@pytest.mark.parametrize("make", WAYS)
def test_the_open_labels_stand_on_the_next_page(make, made):
    pages = sheets(made(small(make()), "docx"))
    assert len(pages) >= 3
    assert any(page[0][0].endswith(MORE) for page in pages[1:])
    for page in pages:
        rows = [row for row in page if row[0] != "End."]
        assert rows[-1][0].startswith("Grade"), page
        assert sum(row[0].endswith(MORE) for row in page) <= 2
        assert MORE not in str(page[2:])
    counts = [row[-1] for page in pages for row in page if row[0].startswith("Grade")]
    assert counts == [f"n{i}" for i in range(len(counts))]


def test_a_page_of_a_listing_starts_with_the_names_of_its_groups(made):
    for kind in ("docx", "rtf"):
        raw = made(listing(), kind)
        pages = sheets(raw) if kind == "docx" else rtf_sheets(raw)
        assert len(pages) > 2
        at = 0
        for page in pages:
            names = [f"Class {at // 20}", f"Term {at // 20}.{at // 5 % 4}"]
            assert page[0] == [*names, f"Grade {at % 5}", f"n{at}"]
            assert [row[0] for row in page[1:]].count(names[0]) == 0
            at += len(page)
        assert at == 40


def test_the_pages_are_nearly_those_of_the_pdf(made):
    for report in (small(by_sections()), small(by_indent()), listing(), subjects()):
        want, pages = drawn(report), sheets(made(report, "docx"))
        assert len(want) > 2 and len(pages) - len(want) in (0, 1)
        # A page of Word can end one row earlier, or two that stay together.
        assert pages[0] == want[0][: len(pages[0])]
        assert len(want[0]) - len(pages[0]) in (0, 1, 2)


def test_rtf_and_word_end_their_pages_at_the_same_row(made):
    report = subjects().add_footnote("N")
    pages = sheets(made(report, "docx"))
    assert len(pages) > 2 and rtf_sheets(made(report, "rtf")) == pages


@pytest.mark.parametrize("edge", ["header", "footer"])
def test_an_edge_of_another_table_ends_the_pages_of_rtf_as_those_of_word(edge, made):
    """It takes room on the pages of this table too, above its rows or below."""
    margins = (1.2, 1, 0.4, 1)  # The footer needs more than its margin.
    other = tr.Report(long(3)).page(margins=margins, fontsize=12)
    other = getattr(other, f"page_{edge}")(left=["a", "b"])
    for rows in range(125, 145):
        both = tr.Report([other, subjects(long(rows)).page(margins=margins)])
        pages = sheets(made(both, "docx"))[1:]
        assert len(pages) > 1 and rtf_sheets(made(both, "rtf"))[-len(pages) :] == pages


def test_the_last_row_of_a_page_does_not_stay_with_the_next(made):
    """That one stands on another page, so Word would take the row there too."""
    whole = subjects(long(90, 90)).page_breaks(keep_together="id")
    for report in (small(by_sections()), whole):
        xml = docx_parts(made(report, "docx"))["word/document.xml"]
        pages = [rows_in(page) for page in xml.split(NEXT)]
        assert len(pages) > 1
        assert not any("<w:keepNext/>" in page[-1] for page in pages)


@pytest.mark.parametrize("font", ["Courier New", "Arial", "Times New Roman"])
@pytest.mark.parametrize("fontsize", [8, 9, 10])
@pytest.mark.parametrize(
    "paper", [("letter", "landscape"), ("letter", "portrait"), ("a4", "portrait")]
)
@pytest.mark.parametrize("extra", ["bare", "full"])
def test_no_page_is_higher_than_that_of_word(font, fontsize, paper, extra, made):
    data = long(240, 11)
    data["text"] = [" ".join(["some words"] * (i * 7 % 23)) for i in range(240)]
    size, orientation = paper
    report = subjects(data, size=size, orientation=orientation, fontsize=fontsize)
    report = report.theme(tr.Theme().font(font)).cells(columns="text", width=2.2)
    labels = {"id": "Subject\nidentifier\nof the study", "term": "T", "text": "Text"}
    report = report.column_headers(labels)
    if extra == "full":
        report = (
            report.page_header(left=["a", "b"], right=["Page {page}", "c"])
            .page_footer(left="Draft", right="{table_page} of {table_pages}")
            .add_footnote("A note of many words. " * 15, "Another note.")
            .borders("between rows")
        )
    file = WordFile(made(report, "docx"))
    pages = file.pages()
    assert len(pages) > 3
    for free, high, table in pages:
        assert free - high >= 2
        # The last two rows of a group stay together, so as much can be free.
        rows, heads, _ = file.table(table)
        most = max(row for row, head in zip(rows, heads, strict=True) if not head)
        assert free - high < 2 * most + 10 or table is pages[-1][2]


@pytest.mark.parametrize("make", WAYS)
def test_no_page_with_labels_is_higher_than_that_of_word(make, made):
    for lines in range(1, 7):
        report = small(make()).title(*["T"] * lines)
        assert min(fits(made(report, "docx"))) >= 2


def same_as_word_would(report, made, monkeypatch):
    """Is the file the one in which Word ends all pages?"""
    now = {kind: made(report, kind) for kind in ("docx", "rtf")}
    for writer in (docx, rtf):
        monkeypatch.setattr(writer, "pages_of", lambda table, *_: [table])
    before = {kind: made(report, kind) for kind in ("docx", "rtf")}
    monkeypatch.undo()
    return [now[kind] == before[kind] for kind in now]


def test_a_table_without_such_rows_or_pages_keeps_its_file(made, monkeypatch):
    plain = tr.Report(long()).title("T")
    unnamed = tr.Report(long(), row_groups="id").row_groups(visible=False)
    for report in (plain, unnamed, subjects(long(20))):
        report = report.page_header(left="A").page_footer(left="B").add_footnote("N")
        assert same_as_word_would(report, made, monkeypatch) == [True, True]
    assert same_as_word_would(subjects(), made, monkeypatch) == [False, False]


@pytest.mark.parametrize("rows", range(30, 48))
def test_a_table_that_fills_one_page_stays_on_it(rows, made, monkeypatch):
    report = subjects(long(rows))
    one = len(lay_out(table_of(report)).pages) == 1
    assert same_as_word_would(report, made, monkeypatch) == [one, one]


def test_a_label_without_the_word_continued(made):
    report = small(by_sections().replace_text({"(continued)": ""}))
    pages = sheets(made(report, "docx"))
    assert pages[1][0] == ["Class 0"] and "(" not in str(pages)
    assert b"continued" not in made(report, "rtf")


def test_every_page_has_the_titles_and_the_bottom_line(made):
    report = subjects().borders("below table", linewidth=1, color="red")
    raw = made(report, "docx")
    for _, _, table in WordFile(raw).pages():
        texts = "".join(node.text or "" for node in table.iter())
        assert "Listing 1" in texts and "term" in texts
    xml = docx_parts(raw)["word/document.xml"]
    line = '<w:bottom w:space="0" w:val="single" w:sz="8" w:color="FF0000"/>'
    assert xml.count(f"<w:tblBorders>{line}</w:tblBorders>") == xml.count("<w:tbl>")
    assert xml.count("<w:tbl>") == xml.count(NEXT) + 1 > 2


def test_a_line_between_two_rows_stands_on_both_pages(made):
    report = subjects().borders(visible=False).borders("between rows", color="red")
    raw = made(report, "docx")
    for _, _, table in WordFile(raw).pages()[:-1]:
        last = table[-1]
        assert all("bottom" in str([e.tag for e in cell.iter()]) for cell in last[1:])


def test_one_section_and_one_entry_for_all_pages(made):
    report = subjects().page_header(right="{table_page} of {table_pages}")
    xml = docx_parts(made(report, "docx"))["word/document.xml"]
    assert xml.count("<w:sectPr>") == 1 and xml.count(" TC ") == 1
    assert xml.count("<w:bookmarkStart") == 1 and xml.count(NEXT) > 1
    text = made(report, "rtf").decode("ascii")
    assert text.count("\\sectd") == text.count("\\tcf") == 1
    assert "SECTIONPAGES" in text and text.count("\\pagebb") == xml.count(NEXT)


def test_each_value_of_pages_begins_again(made):
    data = pd.concat([long(90).assign(arm="A"), long(50).assign(arm="B")])
    report = tr.Report(data, pages="arm", row_groups="id", layout="tabular")
    report = report.blank_lines(visible=False).title("Listing")
    raw = made(report, "docx")
    xml = docx_parts(raw)["word/document.xml"]
    assert xml.count("<w:sectPr>") == 2
    pages = sheets(raw)
    assert sum(row[1] == "term 0" for page in pages for row in page) == 2
    assert all(page[0][0].startswith("S-") for page in pages)
    # The label of the value says that the table goes on.
    assert xml.count("arm: A (continued)") == 2 and xml.count("arm: A<") == 1
    assert xml.count("(continued)") == xml.count(NEXT)


def test_notes_below_the_table_stand_on_its_last_page(made):
    report = subjects().theme("journal").add_footnote("A", "The end.")
    raw = made(report, "docx")
    pages = ["The end." in str(page) for page in sheets(raw)]
    assert pages == [False] * (len(pages) - 1) + [True]
    # Only the rows below the last line say that they have none.
    hidden = docx_parts(raw)["word/document.xml"].split(NEXT)
    assert all("<w:tblBorders>" in one for one in hidden)
    assert ['<w:bottom w:val="nil"/>' in one for one in hidden] == pages


def test_a_row_longer_than_a_page_is_divided_by_word(made):
    data = long(30)
    data.loc[12, "term"] = " ".join(f"w{i}" for i in range(900))
    report = subjects(data).cells(columns="term", width=1.5)
    pages = sheets(made(report, "docx"))
    words = [row[-1] for page in pages for row in page]
    assert words == [" ".join(text.split()) for text in data["term"]]


def test_it_needs_no_font(made, monkeypatch):
    report = subjects()
    want = {kind: made(report, kind) for kind in ("docx", "rtf")}
    monkeypatch.setattr(pdf_fonts, "_FACES", {})
    monkeypatch.setattr(pdf_fonts, "_folders", lambda: iter(()))
    monkeypatch.setattr(pdf_fonts, "installed", lambda font: None)
    for kind, raw in want.items():
        assert made(report, kind) == raw
    with pytest.raises(tr.ReportError, match="A PDF needs the font"):
        made(report, "pdf")


def test_nobody_hears_what_a_pdf_cannot_print(made):
    data = long()
    data.loc[3, "term"] = "\U0001f9ff"
    made(subjects(data), "docx")
    with pytest.warns(tr.ReportWarning, match="for a PDF"):
        made(subjects(data), "pdf")


def test_a_great_tables_table_with_cells_over_several_rows(made):
    data = nested()
    table = GT(data[["term", "grade", "n"]], groupname_col="term", rowname_col="grade")
    raw = made(small(tr.Report(table)), "docx")
    assert min(fits(raw)) >= 2
    assert any(page[0][0].endswith(MORE) for page in sheets(raw))


@settings(
    max_examples=60,
    deadline=4000,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    depths=st.lists(st.integers(0, 3), min_size=1, max_size=70),
    lines=st.lists(st.integers(1, 8), min_size=70, max_size=70),
    margin=st.floats(1.5, 3.2),
    together=st.booleans(),
)
@example(depths=[0, 0, 1, 2], lines=[1, 8, 5, 4], margin=3.1875, together=False)
def test_random_nesting(depths, lines, margin, together, made):
    """The example has a last page with a row that may be divided, and with room."""
    data = pd.DataFrame(
        {
            "x": [f"r{i}" + "\nx" * (lines[i] - 1) for i in range(len(depths))],
            "d": depths,
            "k": [i // 9 for i in range(len(depths))],
        }
    )
    report = tr.Report(data, row_labels="x", indent="d", columns=[]).column_headers(
        {"x": "x"}
    )
    report = report.page(margins=(margin, 1, margin, 1)).cells(columns="x", width=3)
    report = report.page_breaks(keep_together="k" if together else False)
    raw = made(report, "docx")
    seen = []
    for page in sheets(raw):
        texts = [row[0] for row in page]
        repeated = [text for text in texts if text.endswith(MORE)]
        assert texts[: len(repeated)] == repeated and len(texts) > len(repeated)
        seen += texts[len(repeated) :]
    assert seen == [" ".join(text.split()) for text in data["x"]]
    if NEXT in docx_parts(raw)["word/document.xml"]:
        assert min(fits(raw)) >= 2


@pytest.mark.parametrize("margins", [1, 0.4])
def test_another_table_of_the_file_has_a_header_and_notes(margins, made):
    """Then this one has an empty header and footer, which take room too."""
    for rows in range(125, 145):
        bare = subjects(long(rows)).page(margins=margins)
        other = tr.Report(long(3)).add_footnote("N").page_header(left="H")
        both = tr.Report([other.page(margins=margins, fontsize=12), bare])
        assert min(fits(made(both, "docx"))) >= 2


def test_no_word_is_cut_in_a_listing_wider_than_the_page(made):
    """Its columns are as wide as their longest word, and Word needs a hair more."""
    data = long(120).assign(
        **{f"c{k}": [f"v{k}.{i}" for i in range(120)] for k in range(14)}
    )
    tables = pages_of_file(subjects(data))
    assert len(tables) == 2
    for table in tables:
        want = lay_out(table).pages
        pages = lay_out(table, Word(False, False)).pages
        assert len(pages) - len(want) in (0, 1)
        for band in (band for page in pages for band in page):
            for cell, box in zip(band.row.cells, band.boxes, strict=True):
                assert len(box.lines) <= max(len(cell.plain.split()), 1)


def test_no_word_is_cut_in_a_table_that_fills_the_page_exactly(made):
    """One line less in the long text makes the room that the others need."""
    term = [f"a long term of the subject {i:03} with words" for i in range(120)]
    data = long(120).assign(term=term)
    data = data.assign(
        **{f"c{j}": [f"v{j}.{i:03}" for i in range(120)] for j in range(7)}
    )
    width = sum(table_of(subjects(data[["id", "term"]])).widths)
    for free in range(40):
        margin = (11 - width - 7 * (6 * 5.4 + 10.8) / 72 - free / 720) / 2 + 2 / 72
        table = table_of(subjects(data).page(margins=(1, margin, 1, margin)))
        pages = lay_out(table, Word(False, False)).pages
        for band in (band for page in pages for band in page):
            for cell, box in zip(band.row.cells, band.boxes, strict=True):
                assert len(box.lines) <= max(len(cell.plain.split()) - 4, 1), free


@pytest.mark.parametrize("words", [500, 600, 650, 700, 750, 800, 900])
def test_no_page_has_only_labels(words, made):
    """A record nearly as long as a page cannot stand with the row before it."""
    for at in (10, 11, 12, 13):
        rows = [("S-0", f"r{i:04} term") for i in range(10)]
        rows += [("S-1", f"r{i:04} term") for i in range(10, 14)]
        rows += [("S-2", f"r{i:04} term") for i in range(14, 20)]
        rows[at] = ("S-1", f"r{at:04} " + "w " * words)
        data = pd.DataFrame(rows, columns=["id", "term"]).assign(n="1")
        report = tr.Report(data, row_labels="term", row_groups="id").title("T")
        report = report.cells(columns="term", width=3)
        for pages in (sheets(made(report, "docx")), drawn(report)):
            seen = [row[0][:5] for page in pages for row in page if row[0][:1] == "r"]
            assert list(dict.fromkeys(seen)) == [f"r{i:04}" for i in range(20)]
            assert all("term" in str(page) or "w w" in str(page) for page in pages)
        assert names(rtf_sheets(made(report, "rtf"))) == names(
            sheets(made(report, "docx"))
        )


def test_the_labels_stand_again_after_a_record_that_word_divides(made):
    """Word cannot print them on a page that it ends itself, so a new one begins."""
    rows = [("S-0", "r00 " + "w " * 1500, "1")]
    rows += [("S-0", f"r{i:02} term", "1") for i in range(1, 30)]
    data = pd.DataFrame(rows, columns=["id", "term", "n"])
    for layout in ("compact", "tabular"):
        report = tr.Report(data, row_groups="id", layout=layout)
        report = report.cells(columns="term", width=3)
        pages = sheets(made(report, "docx"))
        assert all(page[0][0].startswith("S-0") for page in pages)
        assert "r01 term" in str(pages[1][:2])
        assert "r01" not in str(pages[0]) and "r29" in str(pages[-1])
        assert names(rtf_sheets(made(report, "rtf"))) == names(pages)


def names(pages):
    return [[row[0] for row in page] for page in pages]


def test_a_record_longer_than_a_page_follows_its_labels(made):
    rows = [("Class 0", "Term 0.0", f"Grade {g}", "1") for g in range(3)]
    rows += [("Class 0", "Term 0.1", "Long " + "w " * 1500, "1")]
    rows += [("Class 0", "Term 0.1", f"Grade {g}", "1") for g in range(1, 40)]
    data = pd.DataFrame(rows, columns=["soc", "term", "grade", "n"])
    for some in (data, data.iloc[[*range(3), 4, 3, *range(5, 43)]]):
        report = tr.Report(some, row_labels="grade", row_groups=["soc", "term"])
        report = report.cells(columns="grade", width=3).title("T")
        raw = made(report, "docx")
        pages = sheets(raw)
        page = next(page for page in pages if "Long w" in str(page))
        assert page[0][0].startswith("Class 0")
        assert page[1][0].startswith("Term 0.1")
        assert all("Grade" in str(page) or "Long" in str(page) for page in pages)
        assert all("Grade" in str(page) or "w w" in str(page) for page in drawn(report))
        # Word moves a row to the next page if it may not divide it.
        row = next(
            r for r in rows_in(docx_parts(raw)["word/document.xml"]) if ">Long" in r
        )
        assert "cantSplit" not in row
        text = made(report, "rtf").decode()
        row = next(r for r in text.split("\\trowd") if "Long w" in r)
        assert "\\trkeep" not in row
        assert text.count("\\trkeep") > 40


def rows_in(xml):
    return re.findall("<w:tr>.*?</w:tr>", xml)


def test_a_text_exactly_as_wide_as_its_cell_is_broken_by_word(made):
    data = long().assign(exact="abcd efghi")  # 10 letters of 5.4 pt, and 10.8 pt
    report = subjects(data).cells(columns="exact", width=0.9)
    assert min(fits(made(report, "docx"))) >= 2


def test_small_letters_end_with_a_line_as_high_as_that_of_the_page(made):
    data = long().assign(small="one two three four five six seven eight")
    report = subjects(data).cells(columns="small", width=1.2, fontsize=6)
    assert min(fits(made(report, "docx"))) >= 2


@pytest.mark.parametrize("lines", range(16, 36))
def test_a_label_is_left_out_if_its_row_would_not_fit_below_it(lines, made):
    """Word moves a row that it does not divide, and the label would stand alone."""
    data = pd.DataFrame({"g": "A", "x": ["\n".join("abcdefgh" * 5)[: 2 * lines]] * 4})
    report = tr.Report(data, row_groups="g").cells(columns="x", width=3)
    raw = made(report.page(margins=(1.5, 1, 1.5, 1)), "docx")
    assert min(fits(raw)) >= 2
    rows = [row for page in sheets(raw) for row in page if MORE not in row[0]]
    assert len(rows) == 1 + 4


def test_the_header_and_footer_end_with_a_low_line(made):
    """Word adds one as high as a row behind a table that ends them."""
    report = subjects().page_header(left="A").page_footer(left="B")
    raw = made(report, "docx")
    low = (
        '</w:tbl><w:p><w:pPr><w:spacing w:line="20" w:lineRule="exact"/></w:pPr></w:p>'
    )
    parts = docx_parts(raw)
    assert parts["word/header1.xml"].endswith(f"{low}</w:hdr>")
    assert parts["word/footer1.xml"].endswith(f"{low}</w:ftr>")
    text = made(report, "rtf").decode("ascii")
    assert text.count("\\row\n\\pard\\plain\\sl-1\\slmult0\\fs2\\par\n}") == 3
