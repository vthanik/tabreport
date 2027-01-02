"""Plots and pictures on a page."""

import base64
import io
import json
import pickle
import re
import subprocess
import sys
from pathlib import Path

import matplotlib
import pandas as pd
import pdfplumber
import pytest
from PIL import Image
from readers import docx_parts
from seen import table_of

import tabreport as tr

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import plotnine as p9

HERE = Path(__file__).parent / "figures"
WIDE, HIGH = HERE / "wide.png", HERE / "high.jpg"
NOTE = " ".join(["A long note that needs more than one line."] * 6)


@pytest.fixture
def plot():
    made, axes = plt.subplots(figsize=(6, 3))
    axes.plot([1, 3, 2])
    yield made
    plt.close(made)


@pytest.fixture
def points():
    data = pd.DataFrame({"x": [1, 2, 3], "y": [1, 3, 2]})
    return p9.ggplot(data, p9.aes("x", "y")) + p9.geom_point()


def pictures(pdf):
    """For each page, where its pictures stand, in points."""
    with pdfplumber.open(io.BytesIO(pdf)) as file:
        return [
            [(i["x0"], i["top"], i["x1"], i["bottom"]) for i in page.images]
            for page in file.pages
        ]


# ---- the same as R ----------------------------------------------------------

SAME = {
    "fit": tr.Report(WIDE)
    .title("Figure 1", "Means")
    .add_footnote("One note.")
    .page_header(right="Page {page} of {pages}"),
    "small": tr.Report(WIDE, width=4, align="left")
    .title("Figure 2")
    .add_footnote("First.", NOTE)
    .page(orientation="portrait", size="a4", fontsize=9)
    .page_footer(left="End"),
    "high": tr.Report(HIGH, height=2, align="right"),
    "lines": tr.Report(WIDE)
    .title("Figure 5")
    .page_header(left=list("1234567"))
    .page_footer(left="End"),
    "several": tr.Report([WIDE, HIGH]).title("Figure 4").add_footnote("Both."),
}

# R has an option for the place from top to bottom, so these two tests leave it out.
# Here a picture stands directly below the title, see the test below.


@pytest.mark.parametrize("name", SAME)
def test_rtf_has_the_picture_where_r_has_it(made, name, size_as_in_r):
    def facts(text):
        # R's cell for the picture is the only one with an exact height.
        rows = re.findall(
            r"(?s)\\trrh(-\d+)(.*?)\\cellx(\d+)(.*?)\{\\pict\\(\w+)(.*?)\}", text
        )
        return [
            (
                high,
                wide,
                re.findall(r"\\q[lcr]", mid)[-1],
                kind,
                re.findall(r"goal(\d+)", data),
                re.sub(r"\\\w+|\s", "", data),
            )
            for high, _, wide, mid, kind, data in rows
        ]

    ours = facts(made(SAME[name], "rtf").decode())
    assert ours == facts((HERE / f"{name}.rtf").read_text())
    assert len(ours) == (2 if name == "several" else 1)


@pytest.mark.parametrize("name", SAME)
def test_word_has_the_picture_where_r_has_it(made, name, size_as_in_r):
    def facts(text):
        rows = re.findall(r"<w:tr>(?:(?!<w:tr>).)*<w:drawing>.*?</w:tr>", text)
        return [
            (
                re.findall(r'<w:trHeight[^>]*w:val="(\d+)"', row),
                "exact" in row,
                re.findall(r"<w:jc[^>]*>", row),
                re.findall(r'<wp:extent cx="(\d+)" cy="(\d+)"', row),
            )
            for row in rows
        ]

    ours = facts(docx_parts(made(SAME[name], "docx"))["word/document.xml"])
    assert ours == facts((HERE / f"{name}.xml").read_text())
    assert all(exact for _, exact, *_ in ours)


# ---- plots ------------------------------------------------------------------


def test_a_plot_is_as_large_as_fits_and_keeps_its_shape(
    made, plot, points, monkeypatch
):
    monkeypatch.setattr("tabreport._formats.pdf_plot.MOST", -1)  # as a picture
    several = points | (points + p9.theme(figure_size=(4, 3.5)))
    for one, ratio in (
        (plot, 2),
        (plot.axes[0], 2),
        (points, 6.4 / 4.8),
        (several, 4 / 3.5),
    ):
        report = tr.Report(one).page(fontsize=10)
        [[(left, top, right, low)]] = pictures(made(report, "pdf"))
        assert (right - left) / (low - top) == pytest.approx(ratio, abs=0.01)
        # Letter paper on its side, with 1 inch at each side and one empty line.
        assert right - left == pytest.approx(648, abs=1) or (
            low - top == pytest.approx(456.65, abs=0.5)
        )


def test_a_plot_is_drawn_at_its_size_on_the_page(made, plot, points):
    several = points | points
    for one in (plot, points, several):
        [image] = _images(_docx(tr.Report(one, width=3, height=2), dpi=100))
        assert image.size == (300, 200)
    assert tuple(plot.get_size_inches()) == (6, 3)


def test_a_setting_for_notebooks_does_not_cut_the_plot(made, plot):
    with matplotlib.rc_context({"savefig.bbox": "tight"}):
        [image] = _images(_docx(tr.Report(plot, width=3, height=2), dpi=100))
    assert image.size == (300, 200)


def _docx(report, dpi):
    out = io.BytesIO()
    report.save(out, format="docx", dpi=dpi)
    return out.getvalue()


def _images(docx):
    import zipfile

    with zipfile.ZipFile(io.BytesIO(docx)) as file:
        names = sorted(n for n in file.namelist() if n.startswith("word/media/"))
        return [Image.open(io.BytesIO(file.read(n))) for n in names]


def test_a_picture_file_stays_as_it_is(made):
    for one in (WIDE, str(WIDE), WIDE.read_bytes()):
        text = made(tr.Report(one), "rtf").decode()
        assert WIDE.read_bytes().hex() in text.replace("\n", "")


def test_the_file_can_be_gone_when_the_report_is_saved(made, tmp_path):
    file = tmp_path / "plot.png"
    file.write_bytes(WIDE.read_bytes())
    report = tr.Report(file)
    file.unlink()
    assert made(report, "pdf")


def test_the_place_of_the_plot(made):
    def at(align=None, notes=1):
        report = tr.Report(WIDE, width=2, align=align).title("T")
        report = report.add_footnote(*["N"] * notes).page(fontsize=10)
        [[(left, top, *_)]] = pictures(made(report, "pdf"))
        return round(left), top

    lefts = [at(side)[0] for side in ("left", "center", "right")]
    assert lefts == [72, 324, 576]


@pytest.mark.parametrize("orientation", ["portrait", "landscape"])
def test_the_plot_stands_directly_below_the_title(made, orientation):
    def page(notes):
        report = tr.Report(WIDE, width=3).title("Figure").add_footnote(*["N"] * notes)
        report = report.page(orientation=orientation, fontsize=10)
        file = made(report, "pdf")
        [[(_, top, _, _)]] = pictures(file)
        with pdfplumber.open(io.BytesIO(file)) as opened:
            [title] = opened.pages[0].search("Figure")
        return top, title["bottom"], report

    top, title, report = page(1)
    assert 0 < top - title < 20  # One empty line at most.
    assert page(3)[0] == top  # The number of notes does not move it.
    assert b"\\clvertalt" in made(report, "rtf")
    assert b"\\clvertalc" not in made(report, "rtf")
    word = docx_parts(made(report, "docx"))["word/document.xml"]
    assert "<w:drawing>" in word
    assert 'w:vAlign w:val="center"' not in word


def test_figures_beside_each_other_start_directly_below_their_titles(made):
    """The lower picture hung in the middle of the row."""
    both = [tr.Report(WIDE).title("Inner A"), tr.Report(HIGH).title("Inner B")]
    report = tr.one_page([both]).title("Figure")
    tops = [top for _, top, *_ in pictures(made(report, "pdf"))[0]]
    assert len(tops) == 2
    assert tops[0] == pytest.approx(tops[1], abs=1)
    assert b"\\clvertalc" not in made(report, "rtf")


def test_a_full_page_stays_one_page(made):
    report = (
        tr.Report(HIGH)
        .title("One", "Two", "Three")
        .add_footnote("a", "b", NOTE, NOTE)
        .page_header(left=["1", "2", "3", "4", "5", "6", "7"])
        .page_footer(left=["1", "2"])
    )
    [[(_, top, _, low)]] = pictures(made(report, "pdf"))
    with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
        words = {w["text"]: w for w in file.pages[0].extract_words()}
    assert words["Three"]["bottom"] <= top
    assert low <= words["a"]["top"]


def test_each_plot_of_a_list_has_a_page(made):
    report = tr.Report([WIDE, HIGH]).title("Same title")
    with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
        assert [len(page.images) for page in file.pages] == [1, 1]
        assert all("Same title" in page.extract_text() for page in file.pages)


def test_tables_and_figures_in_one_file(tmp_path):
    table = tr.Report(pd.DataFrame({"a": [1]})).title("Table 1")
    first = tr.Report(WIDE).title("Figure 1")
    second = tr.Report(HIGH).title("Figure 2").page(orientation="portrait")
    files = [tmp_path / f"all.{kind}" for kind in ("pdf", "docx", "rtf", "html", "md")]
    tr.Report([table, first, second]).save(*files)
    with pdfplumber.open(files[0]) as file:
        assert [len(page.images) for page in file.pages] == [0, 1, 1]
        assert [page.width for page in file.pages] == [792, 792, 612]
    assert len(_images(files[1].read_bytes())) == 2


# ---- the steps --------------------------------------------------------------


def test_a_house_style_for_tables_works_on_a_figure(made):
    def house(report):
        return report.theme(ours).title(align="left", color="navy")

    ours = tr.Theme("journal").cells(align="center").blank_lines(visible=True)
    text = made(tr.Report(WIDE).title("T").pipe(house), "rtf")
    assert b"\\ql" in text and b"Times New Roman" in text


@pytest.mark.parametrize(
    ("step", "words"),
    [
        (lambda r: r.column_headers({"a": "A"}), "column_headers()"),
        (lambda r: r.row_labels(bold=True), "row_labels()"),
        (lambda r: r.cells(bold=True), "cells()"),
        (lambda r: r.precision(".1f"), "precision()"),
        (lambda r: r.add_footnote("x", rows="a"), "rows="),
        (lambda r: r.page_breaks(keep_together="a"), "page_breaks()"),
        (lambda r: r.blank_lines(after="a"), "blank_lines()"),
    ],
)
def test_a_step_for_tables_says_so(step, words):
    with pytest.raises(tr.ReportError, match=re.escape(words)):
        step(tr.Report(WIDE)).save(io.BytesIO(), format="rtf")


@pytest.mark.parametrize(
    ("make", "words"),
    [
        (lambda: tr.Report(3), "cannot read 'int'"),
        (lambda: tr.Report(plt), "cannot read 'module'"),
        (lambda: tr.Report([]), "is empty"),
        (lambda: tr.Report("no.png"), "cannot read 'no.png'"),
        (lambda: tr.Report(__file__), "'test_figure.py' is not a PNG or JPEG file"),
        (lambda: tr.Report(b"<svg/>"), "the picture is not a PNG or JPEG"),
        (lambda: tr.Report(WIDE, width=0), "width= is a number of inches"),
        (lambda: tr.Report(WIDE, height=True), "height= is a number of inches"),
        (lambda: tr.Report(WIDE, width="40%"), "of a picture is in inches"),
        (lambda: tr.Report(WIDE, dpi=100), 'write .save("figure.png", dpi=600)'),
        (lambda: tr.Report(WIDE, align="middle"), "align= must be one of"),
        (lambda: tr.Report(WIDE, row_groups="a"), "row_groups= is for a data frame"),
    ],
)
def test_wrong_input(make, words):
    with pytest.raises(tr.ReportError, match=re.escape(words)):
        make()


def test_a_plot_that_does_not_fit(made):
    with pytest.raises(ValueError, match=r"9\.00 x 4\.50 in does not fit.*6\.50 x"):
        made(tr.Report(WIDE, width=9).page(orientation="portrait"), "rtf")
    with pytest.raises(ValueError, match="leave no room for the figure"):
        made(tr.Report(WIDE).title(*["line"] * 40), "rtf")


def test_a_plot_with_an_error_in_it(made, points):
    broken = points + p9.aes(color="nothing")
    with pytest.raises(ValueError, match=r"plot cannot be drawn: .*nothing"):
        made(tr.Report([WIDE, broken]), "pdf")


def test_what_is_printed():
    assert repr(tr.Report(WIDE).title("T")) == "<Report: 1 figure>\n  T"
    two = "<Report: 1 figure>\n\n<Report: 1 figure>"
    assert repr(tr.Report([WIDE, HIGH])) == two


def test_steps_do_not_change_the_first_report():
    first = tr.Report(WIDE)
    first.title("T")
    assert "T" not in repr(first)


def test_the_same_figure_gives_the_same_file(made, plot):
    report = tr.Report(plot).title("T")
    for kind in ("pdf", "docx", "rtf", "html", "md"):
        assert made(report, kind) == made(report, kind)
    assert made(pickle.loads(pickle.dumps(report)), "rtf") == made(report, "rtf")


# ---- the screen -------------------------------------------------------------


def test_the_words_for_people_who_cannot_see_it(made):
    report = tr.Report(WIDE).title("Figure 1", 'Means & "more"')
    assert 'alt="Figure 1 Means &amp; &quot;more&quot;"' in report._repr_html_()
    parts = docx_parts(made(report, "docx"))
    assert "descr='Figure 1 Means &amp; \"more\"'" in parts["word/document.xml"]
    assert 'alt="A line"' in tr.Report(WIDE, alt="A line")._repr_html_()


def test_html_gets_smaller_with_the_screen(made):
    html = made(tr.Report(WIDE).title("T").add_footnote("N"), "html").decode()
    assert base64.b64encode(WIDE.read_bytes()).decode() in html
    assert "width:648pt;height:auto;max-width:100%" in html
    assert "max-width:9in" in html and "<col " not in html


def test_markdown_holds_the_picture(made):
    text = made(
        tr.Report(WIDE, align="right").title("T").add_footnote("N"), "md"
    ).decode()
    assert ' alt="T" ' in text
    lines = [line for line in text.splitlines() if line]
    assert lines[0] == "# T" and lines[2] == "N"
    assert lines[1].startswith('<div align="right"><img src="data:image/png;base64,')


def test_a_notebook_does_not_show_the_plot_twice(plot):
    assert plt.fignum_exists(plot.number)
    tr.Report(plot)._repr_html_()
    assert not plt.fignum_exists(plot.number)


@pytest.mark.parametrize("target", ["docx", "typst", "pdf"])
def test_quarto_gets_a_picture_it_can_put_anywhere(tmp_path, monkeypatch, target):
    file = tmp_path / "info.json"
    file.write_text(json.dumps({"format": {"identifier": {"base-format": target}}}))
    monkeypatch.setenv("QUARTO_EXECUTE_INFO", str(file))
    report = tr.Report(WIDE).title("A *b*").add_footnote("N").add_footnote("X")
    assert report._repr_html_() is None
    text = report._repr_markdown_()
    assert "**A \\*b\\***" in text and text.endswith("N\n\nX")
    assert '{width=6.50in fig-align="center" fig-alt="A \\*b\\*"}' in text


def test_no_plot_package_is_loaded_before_it_is_needed():
    code = (
        "import sys, tabreport as tr\n"
        f"tr.Report({str(WIDE)!r})._repr_html_()\n"
        "print([m for m in ('matplotlib', 'plotnine') if m in sys.modules])"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert done.stdout.strip() == "[]", done.stderr


def test_a_plot_and_the_page_can_have_the_same_font(made):
    with plt.rc_context({"font.family": "Times New Roman"}):
        drawing, axes = plt.subplots(figsize=(4, 2))
        axes.set_title("Inside")
        report = tr.Report(drawing).title("Outside").theme("journal")
        for _ in range(2):  # the fonts of the first file are still there
            with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
                text = file.pages[0].extract_text()
                assert "Outside" in text and "Inside" in text
    plt.close(drawing)


def test_a_journal_prints_the_title_of_a_figure_below_it():
    drawing = plt.figure(figsize=(4, 2))
    report = tr.Report(drawing).title("Figure 2", "Time to recovery")
    plt.close(drawing)
    report = report.add_footnote("Plus signs: censored.")

    def words(one):
        table = table_of(one)
        below = ["".join(p.text for p in c.text) for r in table.body for c in r.cells]
        above = ["".join(p.text for p in line.text) for line in table.titles]
        notes = ["".join(p.text for p in line.text) for line in table.notes]
        return above, [word for word in below if word], notes

    above, below, notes = words(report.theme("journal"))
    assert (above, notes) == ([], [])
    assert below == ["Figure 2. Time to recovery", "Plus signs: censored."]
    above, below, notes = words(report)
    assert above == ["Figure 2", "Time to recovery"]
    assert notes == ["Plus signs: censored."]
