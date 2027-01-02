"""Tables and figures together on one page."""

import io
import json
import pickle
import re

import matplotlib
import pandas as pd
import pdfplumber
import pytest
from great_tables import GT
from PIL import Image
from readers import docx_parts, docx_rows, pdf_lines, pdf_words, unmarked
from seen import Told, pages, whole

import tabreport as tr

matplotlib.use("Agg")
import matplotlib.pyplot as plt

DATA = pd.DataFrame(
    {"id": [f"S-{i:02}" for i in range(1, 6)], "value": [131, 140, 88, 95, 102]}
)
KINDS = ("pdf", "docx", "rtf", "html", "md")
PAGED = ("pdf", "docx", "rtf")


@pytest.fixture(autouse=True)
def _plots_as_pictures(monkeypatch):
    """A picture in a PDF has a size that can be read. test_drawing.py has the lines."""
    monkeypatch.setattr("tabreport._formats.pdf_plot.MOST", -1)


@pytest.fixture
def plot():
    made, axes = plt.subplots(figsize=(7, 3.5))
    axes.plot([1, 3, 2])
    yield made
    plt.close(made)


def table(rows=5, **page):
    data = pd.concat([DATA] * (rows // 5 + 1)).head(rows)
    report = tr.Report(data).column_headers({"id": "Subject", "value": "ALT"})
    return report.page(**page) if page else report


def rtf_words(raw):
    """The text of an RTF file, without pictures and words of the format."""
    text = re.sub(
        r"\{\\pict.*?\}", "[plot]", unmarked(raw.decode("ascii")), flags=re.DOTALL
    )
    text = re.sub(r"\{\\\*\\nesttableprops.*?\}|\{\\nonesttables.*?\}", "", text)
    text = re.sub(r"\\(cell|nestcell|par|line)\b", "\n", text)
    return re.sub(r"\\[a-z]+-?\d* ?|[{}]", "", text)


def all_text(raw, kind):
    if kind == "pdf":
        return "\n".join(line for page in pdf_lines(raw) for line in page)
    if kind == "docx":
        parts = docx_parts(raw)
        both = parts["word/document.xml"] + parts.get("word/footer1.xml", "")
        return re.sub(r"<[^>]+>", "", unmarked(both).replace("</w:p>", "\n"))
    return rtf_words(raw) if kind == "rtf" else raw.decode()


def images(raw):
    with pdfplumber.open(io.BytesIO(raw)) as file:
        return [
            [(i["x0"], i["top"], i["x1"], i["bottom"]) for i in page.images]
            for page in file.pages
        ]


# ---- below each other and beside each other ---------------------------------


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("beside", [False, True])
def test_every_kind_of_file_has_all_parts_once(plot, made, kind, beside):
    parts = [
        tr.Report(plot).add_footnote("Line: mean."),
        table().add_footnote("ALT in U/L."),
    ]
    report = (
        tr.one_page([parts] if beside else parts)
        .title("Figure 1", "ALT over Time")
        .add_footnote("Source: ADLB.")
    )
    raw = made(report, kind)
    text = re.sub(r'alt="[^"]*"', "", all_text(raw, kind))
    for words in ("ALT over Time", "Subject", "Source: ADLB.", "Line: mean."):
        assert text.count(words) == 1, words
    assert all(text.count(name) == 1 for name in DATA["id"])
    assert text.index("Line: mean.") < text.index("ALT in U/L.")
    assert text.index("ALT in U/L.") < text.index("Source: ADLB.")
    if kind == "pdf":
        assert [len(page) for page in images(raw)] == [1]
    if kind == "docx":
        assert len(docx_parts(raw)) and raw.count(b"word/media/image1.png") >= 1


def places(raw):
    [words], [[picture]] = pdf_words(raw), images(raw)
    at = {w["text"]: w for w in words}
    return picture, at["Subject"], at["S-05"]


def test_a_list_puts_the_parts_below_each_other(plot, made):
    raw = made(tr.one_page([tr.Report(plot), table()]).title("T"), "pdf")
    (left, _, right, low), head, last = places(raw)
    # One empty line between them.
    assert 5 < head["top"] - low < 25
    assert left < head["x0"] and last["x1"] < right
    upside = made(tr.one_page([table(), tr.Report(plot)]).title("T"), "pdf")
    (_, top, _, _), _, last = places(upside)
    assert 5 < top - last["bottom"] < 25


def test_a_list_inside_the_list_puts_them_beside_each_other(plot, made):
    raw = made(tr.one_page([[tr.Report(plot), table()]]).title("T"), "pdf")
    (_, top, right, low), head, last = places(raw)
    assert right < head["x0"] and top < last["top"] < low
    raw = made(tr.one_page([[table(), tr.Report(plot)]]).title("T"), "pdf")
    (left, *_), head, last = places(raw)
    assert last["x1"] < left


def test_both_ways_on_one_page(plot, made):
    with pytest.raises(tr.ReportError, match=r"9\.35 in.*at least 4\.5 x 2\.3"):
        made(tr.one_page([[tr.Report(plot), tr.Report(plot)], table()]), "pdf")
    plot.set_size_inches(4, 2)
    report = tr.one_page([[tr.Report(plot), tr.Report(plot)], table()])
    [[first, second]] = images(made(report, "pdf"))
    assert first[2] < second[0] and first[1] == pytest.approx(second[1], abs=1)
    [words] = pdf_words(made(report, "pdf"))
    assert next(w for w in words if w["text"] == "Subject")["top"] > first[3]


def test_two_tables_beside_each_other(made):
    report = tr.one_page([[table(), table(3)]])
    [words] = pdf_words(made(report, "pdf"))
    heads = [w for w in words if w["text"] == "Subject"]
    assert len(heads) == 2 and heads[0]["top"] == heads[1]["top"]
    # The two are in the middle of the page together.
    left, right = heads[0]["x0"], max(w["x1"] for w in words)
    assert left - 0 == pytest.approx(792 - right, abs=12)


def test_word_has_a_table_in_a_table_beside_and_two_tables_below(plot, made):
    parts = [tr.Report(plot), table()]
    below = docx_parts(made(tr.one_page(parts).title("T"), "docx"))["word/document.xml"]
    # Two tables without a paragraph between them become one in Word.
    assert "</w:tbl><w:tbl>" not in below and "</w:tbl></w:tc>" not in below
    assert below.count("<w:tbl>") == 3
    raw = made(tr.one_page([parts]).title("T"), "docx")
    beside = docx_parts(raw)["word/document.xml"]
    assert beside.count("<w:tbl>") == 4 and "</w:tbl></w:tc>" not in beside
    assert docx_rows(raw)[0] == ["T"] or docx_rows(raw)[1] == ["T"]


def test_rtf_is_balanced_and_nests_the_parts_beside(plot, made):
    parts = [tr.Report(plot), table()]
    for report, nested in ((tr.one_page(parts), 0), (tr.one_page([parts]), 7)):
        text = made(report.title("T"), "rtf").decode()
        assert text.count("{") - text.count("\\{") == text.count("}") - text.count(
            "\\}"
        )
        assert text.count("\\nestrow") == nested


# ---- titles and notes -------------------------------------------------------


def notes_of(report):
    [page] = whole(report)
    return ["".join(piece.text for piece in one.text) for one in page.notes]


def test_the_notes_are_there_once_and_the_abbreviations_last():
    first = (
        table()
        .add_footnote({"SD": "standard deviation", "CI": "confidence interval"})
        .add_footnote("Same.", "First only.")
    )
    second = (
        table()
        .add_footnote("Same.", "Second only.")
        .add_footnote({"SD": "standard deviation", "ALT": "x"})
    )
    report = tr.one_page([first, second]).add_footnote("Mine.", "Same.")
    assert notes_of(report) == [
        "Same.",
        "First only.",
        "Second only.",
        "Mine.",
        "Abbreviations: ALT, x; CI, confidence interval; SD, standard deviation.",
    ]


def test_two_meanings_of_a_short_form_are_both_kept():
    first = table().add_footnote({"n": "subjects"})
    second = table().add_footnote({"n": "subjects with a value"})
    with pytest.warns(tr.ReportWarning, match="'n' has 2 meanings"):
        [line] = notes_of(tr.one_page([first, second]))
    assert line == "Abbreviations: n, subjects; n, subjects with a value."


def test_the_marks_go_on_from_part_to_part(made):
    first = table().add_footnote("Unit: U/L.", columns="value")
    second = (
        table()
        .add_footnote("Unit: U/L.", rows={"id": "S-03"})
        .add_footnote("Withdrawn.", rows={"id": "S-02"})
    )
    page = tr.one_page([first, second])
    assert notes_of(page) == ["a Unit: U/L.", "b Withdrawn."]
    html = made(page, "html").decode()
    marks = re.findall(r"(ALT|S-0\d)<sup[^>]*>(\w)</sup>", html)
    assert marks == [("ALT", "a"), ("S-02", "b"), ("S-03", "a")]


def test_a_title_of_a_part_stays_above_it(plot, made):
    report = tr.one_page(
        [tr.Report(plot).title("Means"), table().title("Outliers")]
    ).title("Figure 1")
    for kind in KINDS:
        text = all_text(made(report, kind), kind)
        if kind == "html":
            text = re.sub(r'alt="[^"]*"', "", text)
        assert text.index("Figure 1") < text.index("Means") < text.index("Outliers")
    lines = pdf_lines(made(report, "pdf"))[0]
    assert lines.index("Means") + 1 == lines.index("Outliers")


# ---- size -------------------------------------------------------------------


def size(raw):
    [[(left, top, right, low)]] = images(raw)
    return (right - left) / 72, (low - top) / 72


def test_the_figure_gets_smaller_to_leave_room(plot, made):
    alone = size(made(tr.Report(plot).title("T"), "pdf"))
    some = size(made(tr.one_page([tr.Report(plot), table(10)]).title("T"), "pdf"))
    more = size(made(tr.one_page([tr.Report(plot), table(17)]).title("T"), "pdf"))
    assert alone[0] > some[0] > more[0]
    for width, height in (alone, some, more):
        assert width / height == pytest.approx(2, abs=0.01)


def drawn_texts(monkeypatch, report, made):
    """The size of the smallest letters on the page."""
    seen = []
    from matplotlib.figure import Figure

    save = Figure.savefig

    def spy(self, out, **said):
        seen.append((self.get_size_inches()[0], said["dpi"]))
        return save(self, out, **said)

    with monkeypatch.context() as patch:
        patch.setattr(Figure, "savefig", spy)
        raw = made(report, "pdf")
    [(inches, dpi)] = seen
    # 10 pt letters, drawn on so many inches, and printed on so many.
    return 10 * size(raw)[0] / inches, dpi * inches / size(raw)[0]


def test_its_letters_are_never_smaller_than_six_and_a_half(plot, made, monkeypatch):
    page = {"fontsize": 8}
    for rows in (5, 15, 20):
        report = tr.one_page([tr.Report(plot), table(rows)]).page(**page)
        letters, dpi = drawn_texts(monkeypatch, report, made)
        assert 6.5 <= round(letters, 2) <= 10 and dpi == pytest.approx(300, abs=1)
    assert letters < 9
    with pytest.raises(tr.ReportError, match=r"under 6\.5 pt"):
        made(tr.one_page([tr.Report(plot), table(35)]).page(**page), "pdf")


def test_letters_that_are_small_already_do_not_get_smaller(plot, made):
    plot.axes[0].set_title("tiny", fontsize=5)
    report = tr.one_page([tr.Report(plot), table(5)])
    assert size(made(report, "pdf"))[0] >= 7
    with pytest.raises(tr.ReportError, match=r"at least 7\.0 x 3\.5 in"):
        made(tr.one_page([tr.Report(plot), table(20)]), "pdf")


def test_a_size_that_you_choose_is_kept(plot, made):
    report = tr.one_page([tr.Report(plot, width=3, height=1.2), table(20)])
    assert size(made(report, "pdf")) == pytest.approx((3, 1.2), abs=0.01)
    with pytest.raises(tr.ReportError, match=r"at least 3\.0 x 1\.2 in"):
        made(tr.one_page([tr.Report(plot, width=3, height=1.2), table(33)]), "pdf")


def test_a_picture_file_has_a_least_size_too(made, tmp_path):
    file = tmp_path / "plot.png"
    Image.new("RGB", (900, 450)).save(file)
    assert size(made(tr.one_page([tr.Report(file), table(5)]), "pdf"))[0] > 6
    with pytest.raises(tr.ReportError, match="at least"):
        made(tr.one_page([tr.Report(file), table(20)]), "pdf")


@pytest.mark.parametrize("kind", PAGED)
def test_parts_that_do_not_fit_are_an_error(made, kind):
    with pytest.raises(tr.ReportError) as error:
        made(tr.one_page([table(20), table(20)]), kind)
    message = str(error.value)
    assert "in too high for one page" in message and ".save(" in message
    assert ".page(fontsize=8)" in message


def test_a_screen_has_no_page_that_can_be_too_short(plot, made):
    report = tr.one_page([plot, table(20), table(20)]).title("Both")
    for html in (made(report, "html").decode(), report._repr_html_()):
        assert html.count("<table") == 3 and html.count("<img") == 1


def test_parts_that_are_too_wide_are_an_error(made):
    wide = pd.DataFrame({f"column_{i}": ["a long_word_here"] for i in range(6)})
    with pytest.raises(tr.ReportError, match="too wide"):
        made(tr.one_page([[tr.Report(wide), tr.Report(wide)]]), "pdf")


def test_a_table_beside_a_figure_wraps_its_text_first(plot, made):
    long = DATA.assign(text="A sentence that is much longer than its column needs.")
    raw = made(tr.one_page([[tr.Report(plot), tr.Report(long)]]), "pdf")
    assert size(raw)[0] >= 7 * 6.5 / 10 - 0.01
    text = " ".join(pdf_lines(raw)[0])
    assert text.count("sentence") == 5


@pytest.mark.parametrize(("lines", "most_rows"), [(False, 22), (True, 22)])
def test_a_page_that_is_just_full_stays_one_page(made, lines, most_rows):
    """The lines of a grid need as much room as the empty line above the notes that a
    table without lines has.
    """

    def pages(rows):
        report = tr.one_page([table(3), table(rows)]).title("A", "B").add_footnote("N")
        report = report.page(fontsize=10)
        report = report.borders("all") if lines else report.borders(visible=False)
        return len(pdf_lines(made(report, "pdf")))

    most = 0
    for rows in range(10, 40):
        try:
            assert pages(rows) == 1
        except tr.ReportError:
            break
        most = rows
    # 36 lines of 13 pt. The titles have 4, the note 2, and the first rows 3. There is a
    # gap, a spare line, and 2 headers of 17.5 pt.
    assert most == most_rows


# ---- settings of the page ---------------------------------------------------


def test_the_page_is_that_of_the_first_part_that_sets_it(plot):
    second = table(orientation="portrait").theme(tr.Theme().font("Arial"))
    second = second.page_header(right="Page {page} of {pages}")
    page = tr.one_page([tr.Report(plot), second])._ready()[0].says
    assert (page.page.font, page.page.orientation) == ("Arial", "portrait")
    assert page.page_header == {"right": ("Page {page} of {pages}",)}


def test_a_table_keeps_the_size_that_it_sets(made):
    small = table(fontsize=7)
    report = tr.one_page([table(fontsize=9), small])

    def sizes(report):
        with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
            return sorted({round(c["size"]) for c in file.pages[0].chars})

    assert sizes(report) == [7, 9]
    text = docx_parts(made(report, "docx"))["word/document.xml"]
    assert text.index('w:val="Tabular2"') > text.index("S-05")
    assert sizes(report.page(fontsize=8)) == [7, 9]
    assert sizes(tr.one_page([table(), small]).page(fontsize=8)) == [7, 8]


def test_page_settings_reach_the_tables(made, plot):
    report = tr.one_page([tr.Report(plot), table()])
    assert made(report.borders("all"), "rtf") != made(report, "rtf")
    # A theme works as for a table.
    assert b"Times New Roman" in made(report.title("T").theme("journal"), "rtf")


def test_other_paper_and_a_page_header(made, plot):
    report = (
        tr.one_page([[tr.Report(plot), table()]])
        .title("T", align="left")
        .page(size="a4", orientation="portrait", margins=0.5)
        .page_header(right="Page {page} of {pages}")
    )
    [lines] = pdf_lines(made(report, "pdf"))
    assert lines[0] == "Page 1 of 1"


def test_one_page_in_a_file_with_others(tmp_path, plot):
    arial = table().theme(tr.Theme().font("Arial"))
    page = tr.one_page([tr.Report(plot), arial]).title("Two")
    files = [tmp_path / f"all.{kind}" for kind in KINDS]
    tr.Report([table().title("One"), page, table().title("Three")]).save(*files)
    assert [x[0] for x in pdf_lines(files[0].read_bytes())] == ["One", "Two", "Three"]
    text = docx_parts(files[1].read_bytes())["word/document.xml"]
    assert text.index(">One<") < text.index(">Two<") < text.index(">Three<")


# ---- other packages ---------------------------------------------------------


def test_results_of_other_packages(plot, made):
    figure = Told(plot, add_footnote="Circle: one.", alt="It goes up.")
    data = Told(DATA, add_footnote=["ALT.", {"CI": "confidence interval"}])
    report = tr.one_page([figure, data]).title("T")
    assert notes_of(report) == [
        "Circle: one.",
        "ALT.",
        "Abbreviation: CI, confidence interval.",
    ]
    assert 'alt="It goes up."' in made(report, "html").decode()


def test_a_great_tables_table_keeps_its_own_notes_below_it(plot, made):
    own = tr.Report(GT(DATA).tab_source_note("From GT.")).add_footnote("Mine.")
    report = tr.one_page([own, table().add_footnote("Other.")])
    assert notes_of(report) == ["Mine.", "Other."]
    for kind in KINDS:
        text = all_text(made(report, kind), kind)
        assert text.count("From GT.") == 1 and text.count("Mine.") == 1


# ---- the screen and the numbers ---------------------------------------------


def test_a_notebook_shows_the_page_and_not_the_plot_again(plot):
    html = tr.one_page([[tr.Report(plot), table()]]).title("T")._repr_html_()
    assert "display:flex" in html and "<img" in html
    assert html.count("<div") == html.count("</div")
    assert not plt.fignum_exists(plot.number)


@pytest.mark.parametrize("target", ["docx", "typst"])
def test_quarto_gets_every_part(tmp_path, monkeypatch, plot, target):
    file = tmp_path / "info.json"
    file.write_text(json.dumps({"format": {"identifier": {"base-format": target}}}))
    monkeypatch.setenv("QUARTO_EXECUTE_INFO", str(file))
    report = tr.one_page([[tr.Report(plot), table()]]).title("Top").add_footnote("Low.")
    assert report._repr_html_() is None
    text = report._repr_markdown_()
    places = [text.index(x) for x in ("Top", "![](data:image", "S-01", "Low.")]
    assert places == sorted(places)
    assert ("{=openxml}" in text) == (target == "docx")


def test_a_terminal_shows_the_tables(plot):
    text = repr(
        tr.one_page([tr.Report(plot), table()]).title("Top").add_footnote("Low.")
    )
    lines = [line.strip() for line in text.splitlines()]
    assert lines[0] == "Top" and lines[-1] == "Low." and "[picture]" in lines
    assert "S-05    102" in lines or any(x.startswith("S-05") for x in lines)


def test_the_printed_values_of_each_table(tmp_path, plot):
    page = tr.one_page([tr.Report(plot), table()])
    page.save(tmp_path / "a.rtf", data=True)
    tr.Report([table(), page]).save(tmp_path / "b.rtf", data=True)
    names = sorted(path.name for path in tmp_path.glob("*.csv"))
    assert names == ["a-2.csv", "b-1.csv", "b-2-2.csv"]
    assert len(pd.read_csv(tmp_path / "a-2.csv")) == 5
    with pytest.raises(tr.ReportError, match="several parts"):
        _ = page.frame


def test_the_same_page_gives_the_same_file(made, plot):
    report = tr.one_page([[tr.Report(plot), table()]]).title("T")
    for kind in KINDS:
        assert made(report, kind) == made(report, kind)
    assert made(pickle.loads(pickle.dumps(report)), "rtf") == made(report, "rtf")


def test_the_steps_leave_the_first_report_as_it_was(made):
    first = tr.one_page([table()])
    before = made(first, "rtf")
    first.title("T").add_footnote("N").page(fontsize=7).borders("all")
    assert made(first, "rtf") == before


# ---- mistakes ---------------------------------------------------------------


def made_of(*parts):
    return tr.one_page(list(parts))


@pytest.mark.parametrize(
    ("make", "words"),
    [
        (lambda: tr.one_page([]), "needs a list of tables and figures"),
        (lambda: tr.one_page([[]]), "needs a list of tables and figures"),
        (lambda: tr.one_page(table()), "needs a list of tables and figures"),
        (lambda: tr.one_page([3]), "'int'"),
        (lambda: tr.one_page([tr.one_page([table()])]), "inside a page"),
        (lambda: made_of(table()).cells(columns="idd", bold=True), "'idd'"),
        (lambda: made_of(table()).add_footnote("x", columns="id"), "for that table"),
    ],
)
def test_wrong_input(make, words):
    with pytest.raises(tr.ReportError, match=re.escape(words)):
        whole(make())


@pytest.mark.parametrize(
    "part",
    [
        lambda: tr.Report(DATA, pages="id"),
        lambda: tr.Report(DATA).page_breaks(
            column_groups=[["id"], ["value"]], repeat_columns=[]
        ),
    ],
)
def test_a_part_with_several_pages_is_an_error(part, made):
    with pytest.raises(tr.ReportError, match=r"part 2 has [25] pages"):
        made(tr.one_page([table(), part()]), "pdf")


def test_lines_in_the_singular_are_joined_too():
    one = table().add_footnote("Abbreviation: SD, standard deviation.")
    two = table().add_footnote("Abbreviation: CI, confidence interval.")
    assert notes_of(tr.one_page([one, two])) == [
        "Abbreviations: CI, confidence interval; SD, standard deviation."
    ]
    [line] = notes_of(tr.one_page([one, one]))
    assert line == "Abbreviation: SD, standard deviation."


def test_the_title_of_a_journal_figure_stands_below_it_on_a_shared_page():
    plt.figure(figsize=(4, 2))
    figure = tr.Report(plt.gcf()).title("Figure 1", "Ages")
    plt.close()
    table = tr.Report(pd.DataFrame({"x": ["n"], "v": ["3"]}), row_labels="x")
    page = tr.one_page([figure, table.title("Table 1", "Ages")])
    first = pages(page.theme("journal"))[0].strips[0].tables[0]
    assert first.titles == ()
    printed = ["".join(p.text for p in c.text) for r in first.body for c in r.cells]
    assert [text for text in printed if text] == ["Figure 1. Ages"]
    assert pages(page)[0].strips[0].tables[0].titles
