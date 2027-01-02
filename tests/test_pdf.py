"""Pages, fonts and lines of the PDF."""

import io
import random
import re
import shutil
import threading

import pandas as pd
import pdfplumber
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from readers import pdf_lines, pdf_words, plain
from seen import table_of, titles
from tables import TABLES, demo

import tabreport as tr
from tabreport._formats import pdf_fonts, pdf_layout
from tabreport._formats.pdf import render
from tabreport._formats.pdf_layout import lay_out
from tabreport._measure import generic
from tabreport._model import Border, Cell, Look, Page, Piece, Row, Table

pytestmark = pytest.mark.filterwarnings("ignore:The font Arial has no")


def long_report(rows=200, group=7):
    data = pd.DataFrame(
        {
            "g": [f"group {i // group}" for i in range(rows)],
            "x": [f"row{i}" for i in range(rows)],
            "n": [i * 1.5 for i in range(rows)],
        }
    )
    return (
        tr.Report(data, row_labels="x", row_groups="g")
        .column_headers({"n": "Value"})
        .row_labels(header="Label")
        .title("Long table", "Second line")
        .add_footnote("The note.")
    )


@pytest.mark.parametrize("name", TABLES)
def test_page_size_fonts_and_margins(name, made):
    report = TABLES[name]()
    page = report._ready()[0].says.page
    raw = made(report, "pdf")
    with pdfplumber.open(io.BytesIO(raw)) as file:
        for sheet in file.pages:
            assert (sheet.width, sheet.height) == tuple(t / 20 for t in page.twips)
            for word in sheet.extract_words():
                assert word["x0"] >= page.margins[3] * 72 - 0.1
                assert word["x1"] <= sheet.width - page.margins[1] * 72 + 0.1
                assert word["top"] >= page.margins[0] * 72 - 0.1
                assert word["bottom"] <= sheet.height - page.margins[2] * 72 + 0.1
            for font in sheet.objects.get("char", []):
                assert re.match(
                    r"[A-Z]{6}\+(CourierNew|Arial|Liberation)", font["fontname"]
                )
    assert b"Helvetica" not in raw


def test_lines_of_the_table_are_as_wide_as_the_columns(made):
    edges = table_of(demo()).edges
    with pdfplumber.open(io.BytesIO(made(demo(), "pdf"))) as file:
        lines = file.pages[0].lines
    assert len(lines) == 3
    for line in lines:
        assert line["x1"] - line["x0"] == pytest.approx(edges[-1] / 20, abs=0.01)


def test_no_row_is_lost_and_no_label_stands_alone(made):
    pages = pdf_lines(made(long_report(), "pdf"))
    assert len(pages) > 3
    seen = []
    for page in pages:
        assert page[:3] == ["Long table", "Second line", "Label Value"]
        assert page[-1] == "The note."
        body = page[3:-1]
        assert not body[-1].startswith("group")
        seen += [line.split()[0] for line in body if line.startswith("row")]
    assert seen == [f"row{i}" for i in range(200)]


@pytest.mark.parametrize("lines", range(1, 9))
def test_what_a_page_starts_and_ends_with(lines):
    # Another title line moves every page break down by one row.
    report = long_report(120, 5).title(*["Title"] * lines)
    pages = lay_out(table_of(report)).pages
    for rows in pages:
        assert not rows[0].blank
        assert not rows[-1].blank
        assert not rows[-1].keep or rows is pages[-1]


def test_a_row_taller_than_the_page_is_split(made):
    words = [f"word{i}" for i in range(3000)]
    data = pd.DataFrame({"a": ["first", " ".join(words), "last"], "b": ["1", "2", "3"]})
    pages = pdf_lines(made(tr.Report(data), "pdf"))
    assert len(pages) > 2
    text = " ".join(line for page in pages for line in page)
    assert re.findall(r"word\d+", text) == words
    assert pages[-1][-1].startswith("last")


def test_no_room_for_the_rows_is_an_error(made):
    report = demo().title(*["line"] * 60)
    with pytest.raises(tr.ReportError, match=r"leave no room.*in are missing"):
        made(report, "pdf")
    made(report, "rtf")


@settings(max_examples=150, deadline=2000)
@given(
    rows=st.lists(
        st.tuples(
            st.sampled_from(["body", "group", "blank"]),
            st.text(st.sampled_from("ab \n\u00a0"), max_size=400),
            st.booleans(),
        ),
        min_size=1,
        max_size=60,
    ),
    width=st.floats(0.02, 6),
)
def test_the_page_loop_ends_and_keeps_every_letter(rows, width):
    body = tuple(
        Row((Cell((Piece(text),) if text else (), columns=1),), kind, keep)
        for kind, text, keep in rows
        if kind != "blank" or not text
    ) or (Row((Cell((Piece("a"),)),)),)
    table = Table(Page(margins=(3, 1, 3, 1)), (width,), body=body)
    layout = lay_out(table)
    got = "".join(
        span.text
        for page in layout.pages
        for band in page
        for box in band.boxes
        for line in box.lines
        for span in line.spans
    )
    want = "".join(cell.plain for row in body for cell in row.cells)
    assert re.sub(r"[ \n]", "", got) == re.sub(r"[ \n]", "", want)
    room = 8.5 * 72 - 6 * 72
    assert all(sum(b.height for b in page) <= room + 0.01 for page in layout.pages)


def test_a_cell_as_wide_as_its_text_stays_on_one_line():
    # R's table and the font differ a little, most of all for signs.
    texts = [
        "\u2265 65 and \u2264 75",
        "\u2265" * 40,
        "W" * 30,
        "\u03b1\u03b2\u03b3" * 9,
    ]
    for font in ("Courier New", "Arial", "Times New Roman"):
        for size in (7, 9.5, 10, 12):
            report = tr.Report(pd.DataFrame({"x": texts}))
            report = report.theme(tr.Theme().font(font, fontsize=size))
            for page in lay_out(table_of(report)).pages:
                for band in page:
                    assert [len(box.lines) for box in band.boxes] == [1], font


def test_same_file_each_time_also_from_threads(made):
    want = made(demo(), "pdf")
    table = table_of(demo())
    got = []
    threads = [
        threading.Thread(target=lambda: got.append(render([table]))) for _ in range(8)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert got == [want] * 8


def test_a_pdf_of_several_tables_has_a_bookmark_for_each(made, tmp_path):
    def marks(*reports):
        tr.Report(list(reports)).save(tmp_path / "all.pdf")
        with pdfplumber.open(tmp_path / "all.pdf") as pdf:
            view = pdf.doc.catalog.get("PageMode")
            refs = [page.page_obj.pageid for page in pdf.pages]
            if "Outlines" not in pdf.doc.catalog:
                return view.name, []
            found = []
            for _, title, (page, kind, left, top, zoom), *_ in pdf.doc.get_outlines():
                assert (kind.name, left, not zoom) == ("XYZ", 0, True)
                at = refs.index(page.objid)
                assert top == pdf.pages[at].height
                found.append((title, at + 1))
            return view.name, found

    long = long_report()
    pages = len(pdf_words(made(long, "pdf")))
    assert pages > 1
    plain_one = tr.Report(pd.DataFrame({"x": [1]}))
    assert marks(long, demo(), plain_one) == (
        "UseOutlines",
        [
            ("Long table, Second line", 1),
            (", ".join(titles(demo())), pages + 1),
            (f"Page {pages + 2}", pages + 2),
        ],
    )
    assert marks(long)[1] == []


def test_without_the_font_the_error_says_what_to_install(
    monkeypatch, made, tmp_path, no_faces
):
    monkeypatch.setattr(pdf_fonts, "_folders", lambda: iter([tmp_path]))
    monkeypatch.setattr(pdf_fonts, "installed", lambda font: None)
    with pytest.raises(tr.ReportError, match="fonts-liberation"):
        made(demo(), "pdf")
    made(demo(), "rtf")
    made(demo(), "docx")


@pytest.mark.parametrize(
    ("font", "free"),
    [
        ("Courier New", "LiberationMono"),
        ("Courier New", "Cousine"),
        ("Arial", "Arimo"),
        ("Times New Roman", "Tinos"),
    ],
)
def test_a_computer_with_only_a_free_font_makes_the_same_pdf(
    monkeypatch, made, tmp_path, font, free, no_faces
):
    kind = generic(font)[1]
    report = demo().theme(tr.Theme().font(font))
    want = made(report, "pdf")
    ends = ("Regular", "Bold", "Italic", "BoldItalic")
    for (file, _), end in zip(pdf_fonts._find(kind), ends, strict=True):
        shutil.copy(file, tmp_path / f"{free}-{end}.ttf")
    pdf_fonts._FACES.clear()
    monkeypatch.setattr(pdf_fonts, "_folders", lambda: iter([tmp_path]))
    again = demo().theme(tr.Theme().font(font))
    assert made(again, "pdf") == want


def test_a_letter_the_font_lacks_is_named(made):
    report = tr.Report(pd.DataFrame({"x": ["a\U0001f600", "thin\u2009space"]}))
    with pytest.warns(tr.ReportWarning, match=r"U\+1F600"):
        raw = made(report, "pdf")
    assert [plain(line) for line in pdf_lines(raw)[0]] == ["x", "a?", "thinspace"]


def test_centred_and_right_text_stands_where_it_should(made):
    data = pd.DataFrame({"l": ["x"], "c": ["x"], "r": ["x"]})
    report = (
        tr.Report(data)
        .cells(width=2)
        .cells(columns="c", align="center")
        .cells(columns="r", align="right")
    )
    (words,) = pdf_words(made(report, "pdf"))
    left = (792 - 3 * 144) / 2
    x = [w for w in words if w["text"] == "x"]
    assert x[0]["x0"] == pytest.approx(left + 5.4, abs=0.1)
    assert (x[1]["x0"] + x[1]["x1"]) / 2 == pytest.approx(left + 216, abs=0.1)
    assert x[2]["x1"] == pytest.approx(left + 432 - 5.4, abs=0.1)


def test_random_tables_keep_their_words(made):
    rng = random.Random(1)
    for _ in range(15):
        rows, columns = rng.randint(1, 80), rng.randint(1, 6)
        data = pd.DataFrame(
            {
                f"c{c}": [f"r{r}c{c}" + " w" * rng.randint(0, 12) for r in range(rows)]
                for c in range(columns)
            }
        )
        pages = pdf_words(made(tr.Report(data), "pdf"))
        found = sorted(
            w["text"] for page in pages for w in page if re.match(r"r\d+c\d", w["text"])
        )
        assert found == sorted(f"r{r}c{c}" for r in range(rows) for c in range(columns))


def folders_on(system, monkeypatch, **environ):
    monkeypatch.setattr(pdf_fonts.sys, "platform", system)
    for name in ("WINDIR", "LOCALAPPDATA"):
        monkeypatch.delenv(name, raising=False)
    for name, value in environ.items():
        monkeypatch.setenv(name, value)
    return [folder.as_posix() for folder in pdf_fonts._folders()]


def test_where_fonts_are_looked_for(monkeypatch, tmp_path):
    fonts = tmp_path / "Fonts"
    local = tmp_path / "Microsoft/Windows/Fonts"
    fonts.mkdir()
    local.mkdir(parents=True)
    here = tmp_path.as_posix()
    assert folders_on("win32", monkeypatch, WINDIR=here) == [fonts.as_posix()]
    both = folders_on("win32", monkeypatch, WINDIR=here, LOCALAPPDATA=here)
    assert both == [fonts.as_posix(), local.as_posix()]
    own = tmp_path / ".local/share/fonts"
    own.mkdir(parents=True)
    monkeypatch.setattr(pdf_fonts.Path, "home", lambda: tmp_path)
    assert own.as_posix() in folders_on("linux", monkeypatch)


def test_a_broken_font_file_is_named(monkeypatch, tmp_path):
    bad = tmp_path / "bad.ttf"
    bad.write_bytes(b"no font")
    monkeypatch.setattr(pdf_fonts, "_find", lambda kind: ((bad, 0),) * 4)
    with pytest.raises(tr.ReportError, match=r"Cannot read the font .*bad\.ttf"):
        pdf_fonts._load("mono", False, False)


def test_dashes_and_links_reach_the_pdf():
    dashed = Border("dashed", 1.0, "#000000")
    cell = Cell((Piece("a", link="https://example.org"),), Look(border_left=dashed))
    raw = render([Table(Page(), (1.0,), body=(Row((cell,)),))])
    with pdfplumber.open(io.BytesIO(raw)) as file:
        (page,) = file.pages
        assert [line["dash"][0] for line in page.lines] == [[3, 2]]
        (link,) = page.hyperlinks
        (word,) = page.extract_words()
    assert link["uri"] == "https://example.org"
    assert link["x0"] == pytest.approx(word["x0"], abs=0.1)
    assert link["top"] <= word["bottom"] and link["bottom"] >= word["top"]


def test_letters_that_a_pdf_cannot_join_are_named():
    words = ["\u0645\u0631\u062d\u0628\u0627", "\u05e9\u05dc\u05d5\u05dd", "plain"]
    report = tr.Report(pd.DataFrame({"word": [*words, "\u0939\u093f\u0928\u094d"]}))
    with pytest.warns(tr.ReportWarning) as seen:
        report.save(io.BytesIO(), format="pdf")
    said = [str(w.message) for w in seen if "joins" in str(w.message)]
    assert len(said) == 1
    assert "Arabic, Hebrew, Devanagari" in said[0]


def test_other_letters_have_no_such_warning(recwarn):
    data = pd.DataFrame({"word": ["\u0395\u03bb\u03bb\u03ac\u03b4\u03b1", "Zażółć"]})
    tr.Report(data).save(io.BytesIO(), format="pdf")
    assert not [w for w in recwarn if "joins" in str(w.message)]


def test_a_long_listing_measures_a_repeated_text_once(monkeypatch, tmp_path):
    """50 000 lines took 23 seconds before, and 10 since."""
    asked = []
    real = pdf_layout.break_lines

    def counted(text, *more):
        asked.append("".join(piece.text for piece in text))
        return real(text, *more)

    monkeypatch.setattr(pdf_layout, "break_lines", counted)
    data = pd.DataFrame({"term": ["Headache", "Rash"] * 100, "grade": ["mild"] * 200})
    tr.Report(data).save(tmp_path / "a.pdf")
    assert max(map(asked.count, ("Headache", "Rash", "mild"))) <= 2  # the last row too
    lines = [x for page in pdf_lines((tmp_path / "a.pdf").read_bytes()) for x in page]
    assert lines.count("Headache mild") == lines.count("Rash mild") == 100
