"""Any font of the computer: ``tr.Theme().font()``."""

import io
import re
import zipfile

import matplotlib.pyplot as plt
import pandas as pd
import pdfplumber
import pytest
from readers import docx_parts, pdf_words

import tabreport as tr
from tabreport import _measure
from tabreport._formats import pdf_fonts

tt_lib = pytest.importorskip("fontTools.ttLib")

NUMBERS = pd.DataFrame({"x": list("abcd"), "a": [111.1, 888.8, 1.11, 20.5]})


def font(name, fontsize=None):
    return tr.Theme().font(name, fontsize=fontsize)


@pytest.fixture
def fonts(monkeypatch, tmp_path, no_faces):
    """Adds fonts to those of this computer: ``fonts("Name", "Bold", one=400)``."""
    folder = tmp_path / "fonts"
    folder.mkdir()
    ours = list(pdf_fonts._folders())
    monkeypatch.setattr(pdf_fonts, "_folders", lambda: iter([*ours, folder]))
    caches = (pdf_fonts.installed, pdf_fonts._files, pdf_fonts._names, pdf_fonts.serif)
    forget = [cache.cache_clear for cache in (*caches, _measure._mono)]

    def add(
        name, style="Regular", one=None, figure=True, like="sans", space=0, line=()
    ):
        files = pdf_fonts._find(like)
        font = tt_lib.TTFont(files[style == "Bold"][0])
        for entry in font["name"].names:
            if entry.nameID in (1, 2):
                entry.string = name if entry.nameID == 1 else style
        if one:
            glyph = font.getBestCmap()[ord("1")]
            font["hmtx"][glyph] = (round(one * font["head"].unitsPerEm / 1000), 0)
        if space:
            for sign in (32, 160):
                glyph = font.getBestCmap()[sign]
                wide = round(space * font["head"].unitsPerEm / 1000)
                font["hmtx"][glyph] = (wide, 0)
        if line:
            unit, hhea = font["head"].unitsPerEm, font["hhea"]
            hhea.ascent, hhea.descent, hhea.lineGap = (round(x * unit) for x in line)
        if not figure:
            for table in font["cmap"].tables:
                table.cmap.pop(0x2007, None)
        # A file name says little on Windows: "Gill Sans MT" is in "GIL_____.TTF".
        font.save(folder / f"f{len(list(folder.iterdir()))}.ttf")
        for one_ in forget:
            one_()

    for one in forget:
        one()
    yield add
    for one in forget:
        one()


def words(raw):
    return {w["text"]: w for page in pdf_words(raw) for w in page}


def names(raw):
    with pdfplumber.open(io.BytesIO(raw)) as file:
        return {char["fontname"].split("+")[-1] for char in file.pages[0].chars}


@pytest.mark.parametrize("name", ["House Sans", "house sans", " House  Sans "])
def test_a_font_is_found_by_the_name_that_word_shows(fonts, made, name):
    fonts("House Sans")
    fonts("House Sans", "Bold")
    report = tr.Report(NUMBERS).title("Title").theme(font(name))
    assert "111.1" in words(made(report, "pdf"))
    regular, bold = (pdf_fonts.installed(name)[k] for k in (0, 1))
    assert regular != bold


@pytest.mark.parametrize("name", ["Courier", "Nimbus Mono PS"])
def test_a_pdf_without_courier_new_takes_the_next_font(
    fonts, made, monkeypatch, tmp_path, name, no_faces
):
    want = made(tr.Report(NUMBERS).title("Title"), "pdf")
    fonts(name, like="mono")
    fonts(name, "Bold", like="mono")
    monkeypatch.setattr(pdf_fonts, "_folders", lambda: iter([tmp_path / "fonts"]))
    monkeypatch.setattr(pdf_fonts, "_OF_A_MAC", ())
    assert pdf_fonts._names().keys() == {pdf_fonts._stem(name)}
    pdf_fonts._FACES.clear()
    raw = made(tr.Report(NUMBERS).title("Title"), "pdf")
    assert pdf_words(raw) == pdf_words(want)


@pytest.mark.filterwarnings("ignore:A Word file")
def test_every_format_names_the_font(fonts, made):
    fonts("House Sans")
    fonts("House Sans", "Bold")
    report = tr.Report(NUMBERS).theme(font("House Sans"))
    with zipfile.ZipFile(io.BytesIO(made(report, "docx"))) as file:
        assert 'w:ascii="House Sans"' in file.read("word/styles.xml").decode()
    look = report._repr_html_()
    # A reader without the font sees another one without strokes, not Times.
    assert "'House Sans',sans-serif" in look
    assert "tabular-nums" in look


def test_numbers_stand_in_line_though_the_1_is_narrow(fonts, made):
    fonts("Narrow One", one=400)
    fonts("Narrow One", "Bold", one=400)
    # The program of the user may use the same font with ReportLab.
    path, _ = pdf_fonts.installed("Narrow One")[0]
    own = pdf_fonts.TTFont("own", str(path))
    pdf_fonts.pdfmetrics.registerFont(own)
    raw = made(tr.Report(NUMBERS).theme(font("Narrow One", 10)), "pdf")
    with pdfplumber.open(io.BytesIO(raw)) as file:
        points = [c["x0"] for c in file.pages[0].chars if c["text"] == "."]
        ones = [c for c in file.pages[0].chars if c["text"] == "1"]
    assert len(points) == 4
    assert max(points) - min(points) < 0.05
    assert {round(c["width"], 1) for c in ones} == {5.6}
    # Digits that are searched and copied stay one number.
    assert "111.1" in words(raw)
    face = pdf_fonts.pdfmetrics.getFont("tabreport:Narrow One:00").face
    wide, left = face.hmetrics[face.charToGlyph[ord("1")]]
    # The 1 began at 0. Now it stands in the middle of the place for a digit.
    assert left == pytest.approx((wide - 0.4 * face.unitsPerEm) / 2, abs=1)
    assert own.face.hmetrics[own.face.charToGlyph[ord("1")]] == (819, 0)


def test_arial_does_not_take_a_font_that_the_program_registered(
    monkeypatch, made, no_faces
):
    metrics = pdf_fonts.pdfmetrics
    monkeypatch.setattr(metrics, "_fonts", dict(metrics._fonts))
    monkeypatch.setattr(metrics, "_dynFaceNames", {})
    path, place = pdf_fonts._find("sans")[0]
    own = pdf_fonts.TTFont("own", str(path), subfontIndex=place)
    # The same inner name, but another version of the font with other widths.
    own.face.charWidths = {code: 2000 for code in own.face.charWidths}
    metrics.registerFont(own)
    raw = made(tr.Report(NUMBERS).theme(font("Arial", 10)), "pdf")
    with pdfplumber.open(io.BytesIO(raw)) as file:
        ones = [c for c in file.pages[0].chars if c["text"] == "1"]
    assert {round(c["width"], 1) for c in ones} == {5.6}


def test_numbers_stand_in_line_without_a_space_as_wide_as_a_digit(fonts, made):
    # Calibri has a space of 226 and digits of 507.
    fonts("No Figure", figure=False, space=200)
    fonts("No Figure", "Bold", figure=False, space=200)
    raw = made(tr.Report(NUMBERS).theme(font("No Figure")), "pdf")
    with pdfplumber.open(io.BytesIO(raw)) as file:
        points = [c["x0"] for c in file.pages[0].chars if c["text"] == "."]
    assert max(points) - min(points) < 0.05


def test_100_percent_stands_below_the_other_values(fonts, made):
    # The spaces of Inter are narrower than half a digit.
    for style in ("Regular", "Bold"):
        fonts("Narrow Space", style, figure=False, space=200)
    data = pd.DataFrame({"x": list("abc"), "a": ["74 (93.7)", "1 (50.0)", "1 (100)"]})
    report = tr.Report(data).cells(columns="a", align="decimal")
    raw = made(report.theme(font("Narrow Space")), "pdf")
    with pdfplumber.open(io.BytesIO(raw)) as file:
        starts = [c["x0"] for c in file.pages[0].chars if c["text"] == "("]
    assert len(starts) == 3
    # It was 1.25 points. What is left comes from padding with whole spaces.
    assert max(starts) - min(starts) < 0.5


def test_a_pdf_has_the_line_height_that_word_takes_from_the_font(fonts, made):
    # A row was as high as another number in the font: 9.7 for 12.2 pt in Verdana.
    for style in ("Regular", "Bold"):
        fonts("House Sans", style, line=(1.0, -0.3, 0.1))
    report = tr.Report(NUMBERS).theme(font("House Sans", 10))
    found = words(made(report, "pdf"))
    assert found["b"]["top"] - found["a"]["top"] == pytest.approx(14, abs=0.01)


@pytest.mark.parametrize("notes", [1, 12])
def test_a_figure_leaves_room_for_the_lines_of_a_high_font(fonts, made, notes):
    """Lines were counted as in Arial: with Verdana, Word needed 469 of 468 points."""
    for style in ("Regular", "Bold"):
        fonts("House High", style, line=(1.0, -0.3, 0.1))
    figure, axes = plt.subplots(figsize=(6, 6))
    axes.plot([1, 3, 2])
    report = tr.Report(figure).theme(font("House High", 10)).title("Figure 1", "Title")
    report = report.add_footnote(*[f"Note {i}" for i in range(notes)])
    with pytest.warns(tr.ReportWarning, match="only names the font"):
        parts = docx_parts(made(report.page_footer(left="{program}"), "docx"))
    body = parts["word/document.xml"]
    high = int(re.search(r'<w:trHeight w:val="(\d+)" w:hRule="exact"', body)[1]) / 20
    lines = len(re.findall("<w:tr>", body)) - 1
    lines += len(re.findall("<w:p>", parts["word/footer1.xml"]))
    assert lines >= notes + 2
    assert high + lines * 14 + 1 <= 468
    plt.close(figure)


def test_a_font_whose_letters_have_one_width_counts_as_courier(fonts):
    for style in ("Regular", "Bold"):
        fonts("House Mono", style, like="mono")
        fonts("House Sans", style)
    data = pd.DataFrame({"x": list("ab"), "a": ["22.9 (5.0)", "120 [107, 138]"]})
    report = tr.Report(data, row_labels="x")
    lined = report.theme(font("House Mono"))._repr_html_()
    centred = report.theme(font("House Sans"))._repr_html_()
    assert "\u00a022.9" in lined
    assert "\u00a022.9" not in centred


def test_a_font_that_is_missing_stops():
    with pytest.raises(tr.ReportError, match=r"no font 'Ariel'.*'Arial'"):
        font("Ariel")


def with_font(name):
    """A great_tables table can name any font, also for one column."""
    gt = pytest.importorskip("great_tables")
    here = gt.loc.body(columns="a")
    return tr.Report(gt.GT(NUMBERS).tab_style(gt.style.text(font=name), here))


def from_elsewhere():
    """A stored report, opened on a computer without its font."""
    theme = tr.Theme()._add_look("font", (), {"name": "Ariel"})
    return tr.Report(NUMBERS).theme(theme)


def test_a_pdf_stops_if_the_font_of_a_stored_report_is_missing(made):
    report = from_elsewhere()
    with pytest.raises(tr.ReportError, match=r"'Ariel'.*\.ttf"):
        made(report, "pdf")
    report._repr_html_()


def in_rtf(raw):
    table = raw.decode().split("{\\fonttbl")[1].split("}}")[0]
    return set(re.findall(r" ([^;{}\\]+);", table.replace("{\\*\\falt", "{")))


@pytest.mark.parametrize(
    ("like", "one"),
    [("sans", "Arial"), ("serif", "Times New Roman"), ("mono", "Courier New")],
)
def test_rtf_has_one_of_three_fonts(fonts, made, like, one):
    fonts("House Font", like=like, space=0 if like == "mono" else 150)
    fonts("House Font", "Bold", like=like)
    table = tr.Report(NUMBERS).title("Title")
    want = made(table.theme(font(one)), "rtf")
    # Laid out as with that font, and without a warning.
    assert made(table.theme(font("House Font")), "rtf") == want
    column = with_font("House Font")
    assert made(column, "rtf") == made(with_font(one), "rtf")
    page = tr.one_page([column, table.theme(font("House Font"))])
    assert b"House Font" not in made(page, "rtf")


@pytest.mark.filterwarnings("ignore:A Word file")
def test_only_the_rtf_file_has_another_font(fonts, made, tmp_path):
    fonts("House Sans", one=400)
    fonts("House Sans", "Bold", one=400)
    report = tr.Report(NUMBERS).theme(font("House Sans"))
    kinds = ("docx", "rtf", "pdf")
    report.save(*(tmp_path / f"a.{kind}" for kind in kinds))
    for kind in kinds[1:]:
        assert (tmp_path / f"a.{kind}").read_bytes() == made(report, kind)
    with zipfile.ZipFile(tmp_path / "a.docx") as file:
        assert 'w:ascii="House Sans"' in file.read("word/styles.xml").decode()


def test_a_great_tables_table_has_one_of_three_fonts_in_rtf(fonts, made):
    gt = pytest.importorskip("great_tables")
    fonts("House Serif", like="serif")
    fonts("House Serif", "Bold", like="serif")

    def table(font):
        here = gt.loc.body(columns="a")
        whole = gt.GT(NUMBERS).tab_options(table_font_names=font)
        report = tr.Report(whole.tab_style(gt.style.text(font="House Serif"), here))
        return made(tr.one_page([report, tr.Report(NUMBERS)]), "rtf")

    assert in_rtf(table("House Serif")) <= {"Times New Roman", "Courier New"}
    assert table("House Serif") == table("Times New Roman")


def test_word_warns_that_it_only_names_the_font(fonts, made):
    fonts("House Sans")
    fonts("House Sans", "Bold")
    here = tr.Report(NUMBERS).theme(font("House Sans"))
    away = from_elsewhere()
    both = tr.one_page([away, tr.Report(NUMBERS)])
    with pytest.warns(tr.ReportWarning, match="only names the font 'House Sans'") as w:
        made(here, "docx")
    assert len(w) == 1 and "Arial" not in str(w[0].message)
    for one in (away, both):
        with pytest.warns(tr.ReportWarning, match="font 'Ariel'"):
            made(one, "docx")
        assert b"Ariel" not in made(one, "rtf")
    made(here, "pdf")  # Holds the font, so there is nothing to say.
    made(tr.Report(NUMBERS).theme(font("Times New Roman")), "docx")


def test_a_font_that_is_not_here_gets_more_room():
    # Many fonts, such as Inter and Verdana, are wider than Arial. Without more room a
    # value such as "75.2 (8.59)" would be broken in two lines.
    assert _measure.em("75.2 (8.59)", "Ariel") > 1.1 * _measure.em(
        "75.2 (8.59)", "Arial"
    )


def test_a_font_without_bold_is_named(fonts, made):
    fonts("Thin Only")
    with pytest.warns(tr.ReportWarning, match="no bold form of the font 'Thin Only'"):
        made(tr.Report(NUMBERS).theme(font("Thin Only")), "pdf")


def test_one_font_can_be_written_in_two_ways(fonts, made):
    for style in ("Regular", "Bold"):
        fonts("House Sans", style)
    both = [
        tr.Report(NUMBERS).theme(font(name)) for name in ("House Sans", "house sans")
    ]
    assert "888.8" in words(made(tr.Report(both), "pdf"))


@pytest.mark.parametrize("wrong", ["", "  ", "a;b", 'x"y', "{\\f", 3, ["Arial"]])
def test_what_is_not_the_name_of_a_font(wrong):
    with pytest.raises(tr.ReportError, match="font"):
        font(wrong)
