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
    "fit": tr.figure(WIDE)
    .title("Figure 1", "Means")
    .footnote("One note.")
    .page(page_header={"right": "Page {page} of {npages}"}),
    "small": tr.figure(WIDE, width=4, align="left", valign="bottom")
    .title("Figure 2")
    .footnote("First.", NOTE)
    .page(orientation="portrait", size="a4", font_size=9, page_footer={"left": "End"}),
    "high": tr.figure(HIGH, height=2, align="right", valign="top"),
    "lines": tr.figure(WIDE)
    .title("Figure 5")
    .page(page_header={"left": list("1234567")}, page_footer={"left": "End"}),
    "several": tr.figure([WIDE, HIGH]).title("Figure 4").footnote("Both."),
}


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
                re.findall(r"\\clvertal\w", before),
                wide,
                re.findall(r"\\q[lcr]", mid)[-1],
                kind,
                re.findall(r"goal(\d+)", data),
                re.sub(r"\\\w+|\s", "", data),
            )
            for high, before, wide, mid, kind, data in rows
        ]

    ours = facts(made(SAME[name], "rtf").decode())
    assert ours == facts((HERE / f"{name}.rtf").read_text())
    assert len(ours) == (2 if name == "several" else 1)


@pytest.mark.parametrize("name", SAME)
def test_word_has_the_picture_where_r_has_it(made, name, size_as_in_r):
    def facts(text):
        text = text.replace('<w:vAlign w:val="top"/>', "")  # As without it.
        rows = re.findall(r"<w:tr>(?:(?!<w:tr>).)*<w:drawing>.*?</w:tr>", text)
        return [
            (
                re.findall(r'<w:trHeight[^>]*w:val="(\d+)"', row),
                "exact" in row,
                re.findall(r"<w:vAlign[^>]*>", row),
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
        [[(left, top, right, low)]] = pictures(
            made(tr.figure(one).page(font_size=10), "pdf")
        )
        assert (right - left) / (low - top) == pytest.approx(ratio, abs=0.01)
        # Letter paper on its side, with 1 inch at each side and one empty line.
        assert right - left == pytest.approx(648, abs=1) or (
            low - top == pytest.approx(455, abs=1)
        )


def test_a_plot_is_drawn_at_its_size_on_the_page(made, plot, points):
    several = points | points
    for one in (plot, points, several):
        report = tr.figure(one, width=3, height=2, dpi=100)
        [image] = _images(made(report, "docx"))
        assert image.size == (300, 200)
    assert tuple(plot.get_size_inches()) == (6, 3)


def test_a_setting_for_notebooks_does_not_cut_the_plot(made, plot):
    with matplotlib.rc_context({"savefig.bbox": "tight"}):
        [image] = _images(made(tr.figure(plot, width=3, height=2, dpi=100), "docx"))
    assert image.size == (300, 200)


def _images(docx):
    import zipfile

    with zipfile.ZipFile(io.BytesIO(docx)) as file:
        names = sorted(n for n in file.namelist() if n.startswith("word/media/"))
        return [Image.open(io.BytesIO(file.read(n))) for n in names]


def test_a_picture_file_stays_as_it_is(made):
    for one in (WIDE, str(WIDE), WIDE.read_bytes()):
        text = made(tr.figure(one), "rtf").decode()
        assert WIDE.read_bytes().hex() in text.replace("\n", "")


def test_the_file_can_be_gone_when_the_report_is_saved(made, tmp_path):
    file = tmp_path / "plot.png"
    file.write_bytes(WIDE.read_bytes())
    report = tr.figure(file)
    file.unlink()
    assert made(report, "pdf")


def test_the_place_of_the_plot(made):
    def at(**place):
        report = tr.figure(WIDE, width=2, **place).title("T").footnote("N")
        report = report.page(font_size=10)
        [[(left, top, *_)]] = pictures(made(report, "pdf"))
        return round(left), round(top)

    lefts = [at(align=a)[0] for a in ("left", "center", "right")]
    assert lefts == [72, 324, 576]
    tops = [at(valign=v)[1] for v in ("top", "middle", "bottom")]
    assert tops[0] < tops[1] < tops[2]
    # The titles take three lines of 11.33 points, and the note one.
    assert tops[0] == 72 + 34
    assert tops[1] - tops[0] == pytest.approx(tops[2] - tops[1], abs=1)


def test_a_full_page_stays_one_page(made):
    report = (
        tr.figure(HIGH)
        .title("One", "Two", "Three")
        .footnote("a", "b", NOTE, NOTE)
        .page(
            page_header={"left": ["1", "2", "3", "4", "5", "6", "7"]},
            page_footer={"left": ["1", "2"]},
        )
    )
    [[(_, top, _, low)]] = pictures(made(report, "pdf"))
    with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
        words = {w["text"]: w for w in file.pages[0].extract_words()}
    assert words["Three"]["bottom"] <= top
    assert low <= words["a"]["top"]


def test_each_plot_of_a_list_has_a_page(made):
    report = tr.figure([WIDE, HIGH]).title("Same title")
    with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
        assert [len(page.images) for page in file.pages] == [1, 1]
        assert all("Same title" in page.extract_text() for page in file.pages)


def test_tables_and_figures_in_one_file(tmp_path):
    table = tr.Report(pd.DataFrame({"a": [1]})).title("Table 1")
    first = tr.figure(WIDE).title("Figure 1")
    second = tr.figure(HIGH).title("Figure 2").page(orientation="portrait")
    files = [tmp_path / f"all.{kind}" for kind in ("pdf", "docx", "rtf", "html", "md")]
    tr.save([table, first, second], *files)
    with pdfplumber.open(files[0]) as file:
        assert [len(page.images) for page in file.pages] == [0, 1, 1]
        assert [page.width for page in file.pages] == [792, 792, 612]
    assert len(_images(files[1].read_bytes())) == 2


# ---- the steps --------------------------------------------------------------


def test_a_house_style_for_tables_works_on_a_figure(made):
    def house(report):
        return report.page(
            font="Arial", stripe="#EEEEEE", lines="grid", row_height=20, full_width=True
        ).style(part="title", align="left", color="navy")

    text = made(tr.figure(WIDE).title("T").pipe(house).pipe(tr.journal), "rtf")
    assert b"\\ql" in text and b"Times New Roman" in text


def test_notes_on_a_page_of_their_own(made):
    report = tr.figure(WIDE).footnote("Long text.", own_page=True)
    with pdfplumber.open(io.BytesIO(made(report, "pdf"))) as file:
        first, second = file.pages
        assert len(first.images) == 1 and "Long" not in first.extract_text()
        assert "Long text." in second.extract_text()


@pytest.mark.parametrize(
    ("step", "words"),
    [
        (lambda r: r.groups("a"), "groups() is for a table"),
        (lambda r: r.show_n({"a": 1}), "show_n() is for a table"),
        (lambda r: r.style(bold=True), "style() is for a table"),
        (lambda r: r.style(part="header", bold=True), "part='header'"),
        (lambda r: r.style(columns="a", part="title", bold=True), "columns="),
        (lambda r: r.footnote("x", part="title"), "with a place"),
        (lambda r: r.page(keep_together="a"), "is for a table"),
    ],
)
def test_a_step_for_tables_says_so(step, words):
    with pytest.raises(ValueError, match=re.escape(words)):
        step(tr.figure(WIDE))


@pytest.mark.parametrize(
    ("make", "words"),
    [
        (lambda: tr.figure(3), "not 'int'"),
        (lambda: tr.figure(plt), "not 'module'"),
        (lambda: tr.figure([]), "is empty"),
        (lambda: tr.figure("no.png"), "cannot read 'no.png'"),
        (lambda: tr.figure(__file__), "'test_figure.py' is not a PNG or JPEG file"),
        (lambda: tr.figure(b"<svg/>"), "the picture is not a PNG or JPEG"),
        (lambda: tr.figure(WIDE, width=0), "width= must be a number above 0"),
        (lambda: tr.figure(WIDE, height=True), "height= must be"),
        (lambda: tr.figure(WIDE, dpi=None), "dpi= must be"),
        (lambda: tr.figure(WIDE, align="middle"), "align= must be one of"),
        (lambda: tr.figure(WIDE, valign="center"), "valign= must be one of"),
        (lambda: tr.Report(plt.Figure()), "tr.figure()"),
    ],
)
def test_wrong_input(make, words):
    with pytest.raises(tr.ReportError, match=re.escape(words)):
        make()


def test_a_plot_that_does_not_fit(made):
    with pytest.raises(ValueError, match=r"9\.00 x 4\.50 in does not fit.*6\.50 x"):
        made(tr.figure(WIDE, width=9).page(orientation="portrait"), "rtf")
    with pytest.raises(ValueError, match="leave no room for the figure"):
        made(tr.figure(WIDE).title(*["line"] * 40), "rtf")


def test_a_plot_with_an_error_in_it(made, points):
    broken = points + p9.aes(color="nothing")
    with pytest.raises(ValueError, match=r"plot 2 cannot be drawn: .*nothing"):
        made(tr.figure([WIDE, broken]), "pdf")


def test_what_is_printed():
    assert repr(tr.figure(WIDE).title("T")) == "<Report: 1 figure>\n  T"
    assert repr(tr.figure([WIDE, HIGH])) == "<Report: 2 figures>"


def test_steps_do_not_change_the_first_report():
    first = tr.figure(WIDE)
    first.title("T")
    assert "T" not in repr(first)


def test_the_same_figure_gives_the_same_file(made, plot):
    report = tr.figure(plot).title("T")
    for kind in ("pdf", "docx", "rtf", "html", "md"):
        assert made(report, kind) == made(report, kind)
    assert made(pickle.loads(pickle.dumps(report)), "rtf") == made(report, "rtf")


# ---- the screen -------------------------------------------------------------


def test_the_words_for_people_who_cannot_see_it(made):
    report = tr.figure(WIDE).title("Figure 1", 'Means & "more"')
    assert 'alt="Figure 1 Means &amp; &quot;more&quot;"' in report._repr_html_()
    parts = docx_parts(made(report, "docx"))
    assert "descr='Figure 1 Means &amp; \"more\"'" in parts["word/document.xml"]
    assert 'alt="A line"' in tr.figure(WIDE, alt="A line")._repr_html_()


def test_html_gets_smaller_with_the_screen(made):
    html = made(tr.figure(WIDE).title("T").footnote("N"), "html").decode()
    assert base64.b64encode(WIDE.read_bytes()).decode() in html
    assert "width:648pt;height:auto;max-width:100%" in html
    assert "max-width:9in" in html and "<col " not in html


def test_markdown_holds_the_picture(made):
    text = made(tr.figure(WIDE, align="right").title("T").footnote("N"), "md").decode()
    assert ' alt="T" ' in text
    lines = [line for line in text.splitlines() if line]
    assert lines[0] == "# T" and lines[2] == "N"
    assert lines[1].startswith('<div align="right"><img src="data:image/png;base64,')


def test_a_notebook_does_not_show_the_plot_twice(plot):
    assert plt.fignum_exists(plot.number)
    tr.figure(plot)._repr_html_()
    assert not plt.fignum_exists(plot.number)


@pytest.mark.parametrize("target", ["docx", "typst", "pdf"])
def test_quarto_gets_a_picture_it_can_put_anywhere(tmp_path, monkeypatch, target):
    file = tmp_path / "info.json"
    file.write_text(json.dumps({"format": {"identifier": {"base-format": target}}}))
    monkeypatch.setenv("QUARTO_EXECUTE_INFO", str(file))
    report = tr.figure(WIDE).title("A *b*").footnote("N").footnote("X", own_page=True)
    assert report._repr_html_() is None
    text = report._repr_markdown_()
    assert "**A \\*b\\***" in text and text.endswith("N\n\nX")
    assert '{width=6.50in fig-align="center" fig-alt="A \\*b\\*"}' in text


def test_no_plot_package_is_loaded_before_it_is_needed():
    code = (
        "import sys, tabreport as tr\n"
        f"tr.figure({str(WIDE)!r})._repr_html_()\n"
        "print([m for m in ('matplotlib', 'plotnine') if m in sys.modules])"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert done.stdout.strip() == "[]", done.stderr
