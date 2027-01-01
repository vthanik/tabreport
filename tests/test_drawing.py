"""Plots that draw themselves in the size of the page, and plots as lines in a PDF."""

import io
import re

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pdfplumber
import pypdfium2
import pytest
from PIL import Image
from reportlab.pdfgen.canvas import Canvas

import tabreport as tr
from tabreport._formats import pdf_plot


class Curve:
    """A plot of another package. It notes which sizes it was asked for."""

    def __init__(self) -> None:
        self.sizes: list[tuple[float, float]] = []

    def __tabreport__(self):
        return {"add_footnote": ["First.", "Second.", "Third."], "alt": "A curve"}

    def fit(self, width: float, height: float) -> tuple[float, float]:
        return width, min(height, 0.4 * width)

    def least(self, width: float | None = None) -> tuple[float, float]:
        return width or 2.0, 1.5

    def draw(self, width: float, height: float):
        from matplotlib.figure import Figure

        self.sizes.append((round(width, 3), round(height, 3)))
        out = Figure(figsize=(width, height))
        out.text(0.1, 0.5, "Letters of 9 pt", fontsize=9, family="Arial")
        return out


def pdf_of(report):
    out = io.BytesIO()
    report.save(out, format="pdf")
    return pdfplumber.open(out)


def test_a_drawing_gets_the_size_it_asked_for_in_rtf_and_pdf(tmp_path):
    curve = Curve()
    report = tr.Report(curve).title("A title")
    report.save(tmp_path / "a.rtf")
    rtf = (tmp_path / "a.rtf").read_text()
    wide, high = (
        int(re.search(rf"\\pic{w}goal(\d+)", rtf)[1]) / 1440 for w in ("w", "h")
    )
    assert (wide, high) == pytest.approx((9.0, 3.6), abs=0.01)
    pdf_of(report)
    assert set(curve.sizes) == {(9.0, 3.6)}


def test_the_letters_of_a_drawing_keep_their_size_beside_a_table():
    curve, table = Curve(), tr.Report(pd.DataFrame({"Arm": ["A", "B"], "n": [1, 2]}))
    for rows in ([[curve, table]], [curve, table]):
        page = pdf_of(tr.one_page(rows)).pages[0]
        sizes = {round(c["size"], 2) for c in page.chars if "Arial" in c["fontname"]}
        assert sizes == {9.0}
    assert min(wide for wide, _ in curve.sizes) < 9


def test_a_drawing_with_too_little_room_says_what_it_needs():
    table = tr.Report(pd.DataFrame({"n": range(33)}))
    with pytest.raises(tr.ReportError, match=r"need at least 9\.0 x 1\.5 in"):
        pdf_of(tr.one_page([Curve(), table]))


def everything():
    """One of each kind of thing that matplotlib draws."""
    some = np.random.default_rng(1)
    figure, (a, b) = plt.subplots(1, 2, figsize=(8, 4))
    a.scatter(some.random(50), some.random(50), c=some.random(50), alpha=0.6)
    a.plot([0, 1], [1, 0], "--", color="red", lw=2)
    a.set_xlim(0.1, 0.9)
    a.set_title(r"$\alpha^2$ and text")
    a.set_ylabel("Height (m)", family="Arial")
    b.imshow(some.random((6, 6)))
    b.bar([1, 3], [3, 4], hatch="//", fc="orange", ec="black", alpha=0.7)
    b.fill_between([0, 2, 5], [0, 1, 3], [1, 3, 5], step="post", alpha=0.3)
    return figure


def test_a_plot_is_lines_and_letters_in_a_pdf():
    page = pdf_of(tr.Report(everything())).pages[0]
    assert len(page.images) == 1  # only what is a picture in the plot too
    assert "Height (m)" in "".join(c["text"] for c in page.chars if not c["upright"])


def test_a_plot_in_a_pdf_looks_as_its_picture():
    figure, picture, out = everything(), io.BytesIO(), io.BytesIO()
    figure.savefig(picture, format="png", dpi=100)
    canvas = Canvas(out, pagesize=(8 * 72, 4 * 72))
    pdf_plot.draw(canvas, figure, 0, 0, 8 * 72, 4 * 72)
    canvas.save()
    page = pypdfium2.PdfDocument(out.getvalue())[0].render(scale=100 / 72).to_pil()

    def tiles(image: Image.Image) -> np.ndarray:
        small = image.convert("RGB").resize((160, 80), Image.Resampling.BOX)
        return np.asarray(small, float)

    far = np.abs(tiles(page) - tiles(Image.open(picture))).max(axis=2)
    # 0.0009 when right. Without hatching 0.004, without clipping 0.006, text 0.014.
    assert (far > 40).mean() < 0.002


def test_a_plot_with_very_many_points_stays_a_picture():
    figure, axes = plt.subplots()
    axes.scatter(np.arange(60_000), np.arange(60_000))
    page = pdf_of(tr.Report(figure)).pages[0]
    assert len(page.images) == 1 and not page.curves


def test_a_plot_keeps_its_own_size_and_resolution():
    figure = everything()
    pdf_of(tr.Report(figure, width=5))
    assert tuple(figure.get_size_inches()) == (8, 4)
    assert figure.dpi == plt.rcParams["figure.dpi"]


class OfOneSex(Curve):
    """A drawing of one page, which says what its page shows."""

    def __init__(self, sex: str, said: tuple[str, ...] = ()) -> None:
        super().__init__()
        self.values, self.said = {"sex": sex}, said

    def titled(self, titles: tuple[str, ...]) -> "OfOneSex":
        return OfOneSex(self.values["sex"], titles)


class BySex:
    def __tabreport__(self):
        return {"data": [OfOneSex("F"), OfOneSex("M")]}


def test_a_title_and_a_footnote_name_the_values_that_a_drawing_says():
    report = tr.Report(BySex()).title("Age, {sex}").add_footnote("Sex: {sex}.")
    with pdf_of(report) as pdf:
        pages = [page.extract_text() for page in pdf.pages]
    assert ["Age, F" in p and "Sex: F." in p for p in pages] == [True, False]
    assert ["Age, M" in p and "Sex: M." in p for p in pages] == [False, True]
    assert "Age, F" in repr(report)


def test_a_drawing_hears_the_titles_of_the_report():
    (one, _) = tr.Report(BySex()).title("Age, {sex}")._ready()
    assert one.figure.plot.said == ("Age, {sex}",)


def test_a_name_that_no_drawing_says_is_an_error():
    with pytest.raises(tr.ReportError, match="arm"):
        tr.Report(OfOneSex("F")).title("Age, {arm}").save(io.BytesIO(), format="pdf")


class Titled(BySex):
    """An object with a title of its own on each of its pages."""

    def __tabreport__(self):
        pages = [tr.Report(OfOneSex(sex)).title("Own, {sex}") for sex in "FM"]
        return {"data": pages}


def texts_of(report):
    with pdf_of(report) as pdf:
        return [page.extract_text() for page in pdf.pages]


def test_the_title_of_a_report_replaces_that_of_an_object_with_pages():
    here = texts_of(tr.Report(Titled()).title("Report, {sex}"))
    assert [p.splitlines()[0] for p in here] == ["Report, F", "Report, M"]
    assert [p.splitlines()[0] for p in texts_of(tr.Report(Titled()))] == [
        "Own, F",
        "Own, M",
    ]


def test_every_line_of_a_report_reaches_each_page_of_an_object():
    report = tr.Report(Titled()).add_footnote("Fourth.")
    report = report.page_header(left="Head").page_footer(left="Foot")
    for page in texts_of(report):
        lines = page.splitlines()
        assert lines[0] == "Head" and lines[-1] == "Foot"
        assert lines.index("Third.") < lines.index("Fourth.")


def test_a_step_for_tables_is_an_error_for_an_object_of_figures():
    with pytest.raises(tr.ReportError, match="column_headings"):
        tr.Report(Titled()).column_headings({"a": "A"}).save(io.BytesIO(), format="pdf")


def test_an_object_in_a_list_keeps_its_title_with_and_without_pages():
    several = tr.Report([Titled(), tr.Report(Curve()).title("Own")]).title("List")
    assert [p.splitlines()[0] for p in texts_of(several)] == ["Own, F", "Own, M", "Own"]
    said = tr.Report(Titled()).title("Said")
    (one, *_) = texts_of(tr.Report([said, Curve()]).title("List"))
    assert one.splitlines()[0] == "Said"


def test_the_parts_of_a_page_name_their_values():
    part = tr.Report(OfOneSex("F")).title("Age, {sex}")
    part = part.add_footnote("Sex: {sex}.")
    (text,) = texts_of(tr.one_page([part, tr.Report(Curve()).title("All")]))
    assert all(one in text for one in ("Age, F", "All", "Sex: F."))
    assert "Age, F" in repr(tr.one_page([part]))


def test_an_object_with_pages_as_part_of_a_page_says_what_to_write():
    with pytest.raises(tr.ReportError, match="part 2 has 2 pages of its own") as error:
        tr.one_page([Curve(), Titled()])
    assert "where=" in str(error.value)
