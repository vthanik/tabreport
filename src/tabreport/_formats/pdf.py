"""Draw the finished table as a PDF, with ReportLab."""

from __future__ import annotations

import functools
import io
import unicodedata
from collections.abc import Mapping, Sequence
from itertools import islice
from typing import TypeVar

from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from .._errors import warn
from .._measure import SCRIPT_SIZE
from .._model import Border, Field, Image, Table
from . import reports, turned
from .pdf_fonts import face
from .pdf_layout import (
    MIDDLE,
    Band,
    Box,
    Layout,
    TextLine,
    lay_out,
    page_edge,
)

T = TypeVar("T")

_BLACK = "#000000"
_DASHES = {
    "dashed": (3.0, 2.0),
    "dotted": (1.0, 1.0),
    "dashdot": (3.0, 1.5, 1.0, 1.5),
}


def render(tables: Sequence[Table]) -> bytes:
    table = tables[0]
    page = table.page
    out = io.BytesIO()
    canvas = Canvas(
        out,
        pagesize=tuple(t / 20 for t in page.twips),
        pageCompression=1,
        invariant=1,
        # Else ReportLab names Helvetica, which is then not inside the file.
        initialFontName=face(page.font, False, False).name,
        initialFontSize=page.font_size,
    )
    canvas.setTitle(table.name or "Table")
    canvas.setCreator("tabreport")
    canvas.setAuthor("")
    canvas.setSubject("")
    _check([one for table in tables for one in table.every])
    layouts = [lay_out(table) for table in tables]
    numbers = _numbers(tables, [len(layout.pages) for layout in layouts])
    number = 1
    starts = [table for table in tables if not table.panel]
    for table, layout in zip(tables, layouts, strict=True):
        if len(starts) > 1 and not table.panel:
            _bookmark(table, canvas, number)
        _draw(table, layout, canvas, numbers[number - 1 :])
        number += len(layout.pages)
    canvas.save()
    return out.getvalue()


def _numbers(tables: Sequence[Table], counts: Sequence[int]) -> list[dict[Field, int]]:
    """What each page of the file prints for ``{page}`` and the others."""
    out: list[dict[Field, int]] = []
    left = iter(counts)
    for some in reports(tables):
        own = sum(islice(left, len(some)))
        out += [
            {
                "page": len(out) + i,
                "pages": sum(counts),
                "table_page": i,
                "table_pages": own,
            }
            for i in range(1, own + 1)
        ]
    return out


def _bookmark(table: Table, canvas: Canvas, number: int) -> None:
    """Name this page in the list beside the pages, which opens with the file."""
    name = table.entry or f"Page {number}"
    # The top of the page, and the zoom stays as the reader has it.
    top = table.page.twips[1] / 20
    canvas.bookmarkPage(f"page-{number}", "XYZ", left=0, top=top)
    canvas.addOutlineEntry(name, f"page-{number}")
    canvas.showOutline()


def _check(tables: Sequence[Table]) -> None:
    """Name the scripts that ReportLab draws letter by letter, from the left."""
    lines = (line for t in tables for line in (*t.titles, *t.notes))
    rows = (row for t in tables for row in (*t.header, *t.body))
    texts = [*(line.text for line in lines), *(c.text for r in rows for c in r.cells)]
    found = {
        unicodedata.name(char, "?").split()[0].title(): None
        for char in dict.fromkeys(c for text in texts for p in text for c in p.text)
        if unicodedata.bidirectional(char) in ("R", "AL")
        or 0x0900 <= ord(char) < 0x0E00
        or 0x0F00 <= ord(char) < 0x10A0
        or 0x1780 <= ord(char) < 0x1800
    }
    if found:
        warn(
            f"The PDF does not print {', '.join(found)} text right yet: it joins no "
            f"letters and writes from the left. Use a Word or RTF file for it."
        )


def _draw(
    table: Table, layout: Layout, canvas: Canvas, numbers: Sequence[Mapping[Field, int]]
) -> None:
    width, height = (t / 20 for t in table.page.twips)
    canvas.setPageSize((width, height))
    _, _, bottom, left = (m / 20 for m in table.page.margin_twips)
    pen = _Pen(canvas)
    foot = bottom + layout.foot
    notes = foot + sum(band.height for band in layout.notes)
    for i, rows in enumerate(layout.pages):
        head = layout.head_later if i else layout.head
        above = page_edge(table, table.page_header, numbers[i])
        below = page_edge(table, table.page_footer, numbers[i])
        pen.bands(above, left, height - layout.page_top)
        pen.bands([*head, *rows], left + layout.left, height - layout.top)
        for bands, right, down in layout.parts:
            pen.bands(bands, left + right, height - layout.top - down)
        pen.bands(layout.notes, left, notes)
        pen.bands(below, left, foot)
        canvas.showPage()


class _Pen:
    """Draws, and says a colour or width only when it changes."""

    def __init__(self, canvas: Canvas) -> None:
        self.canvas = canvas

    def bands(self, bands: Sequence[Band], x: float, y: float) -> None:
        """Draw rows from ``y`` down. Lines come last, on top of the colours."""
        lines = []
        for i, band in enumerate(bands):
            low = y - band.height
            fills = [(b.left, b.right, b.look.background) for b in band.boxes]
            for start, end, color in _runs(fills):
                self.canvas.setFillColor(color)
                self.canvas.rect(x + start, low, end - start, band.height, 0, 1)
            for box in band.boxes:
                if box.rows:
                    under = bands[i : i + box.rows]
                    self.box(box, x, y, sum(b.height for b in under))
            lines.append((band, y, low))
            y = low
        for band, high, low in lines:
            for side, at in (("top", high), ("bottom", low)):
                short = band.inset and side == "bottom"
                edges = [
                    (
                        b.text_left if short else b.left,
                        b.text_right if short else b.right,
                        getattr(b.look, f"border_{side}"),
                    )
                    for b in band.boxes
                ]
                for start, end, border in _runs(edges):
                    self.rule(border, x + start, at, x + end, at)
        # After all others, else the next row cuts them.
        for band, high, low in lines:
            for box in band.boxes:
                if box.look.border_left:
                    self.rule(
                        box.look.border_left, x + box.left, high, x + box.left, low
                    )
                if box.look.border_right:
                    self.rule(
                        box.look.border_right, x + box.right, high, x + box.right, low
                    )

    def box(self, box: Box, x: float, y: float, height: float) -> None:
        if box.look.rotate:
            self.turned(box, x, y, height)
            return
        free = height - box.height
        at = y - box.pad_top
        if box.look.valign == "bottom":
            at -= free
        elif box.look.valign == "middle":
            at -= free / 2
        for line in box.lines:
            room = box.text_right - box.text_left - line.width
            shift = {"center": room / 2, "right": room}.get(box.look.align or "", 0.0)
            self.line(line, x + box.text_left + shift, at - line.above)
            at -= line.height

    def turned(self, box: Box, x: float, y: float, height: float) -> None:
        """Text that runs up or down. Its first line is on the left or right."""
        canvas, look = self.canvas, turned(box.look)
        up = look.rotate == 90
        length = height - box.pad_top - box.pad_bottom
        free = box.text_right - box.text_left - box.text_height
        at = {"middle": free / 2, "bottom": free}.get(look.valign or "", 0.0)
        canvas.saveState()
        if up:
            canvas.translate(x + box.text_left, y - height + box.pad_bottom)
        else:
            canvas.translate(x + box.text_right, y - box.pad_top)
        canvas.rotate(90 if up else -90)
        for line in box.lines:
            room = length - line.width
            shift = {"center": room / 2, "right": room}.get(look.align or "", 0.0)
            self.line(line, shift, -at - line.above)
            at += line.height
        canvas.restoreState()

    def image(self, image: Image, x: float, y: float) -> None:
        """A plot as lines and letters. A picture, or a plot of too much, as it is."""
        if image.plot is not None:
            from . import pdf_plot

            draw = functools.partial(
                pdf_plot.draw, self.canvas, x=x, y=y, width=image.width,
                height=image.height,
            )  # fmt: skip
            try:
                image.plot(draw)
                return
            except pdf_plot.TooMuch:
                pass
        picture = ImageReader(io.BytesIO(image.data))
        self.canvas.drawImage(picture, x, y, image.width, image.height, mask="auto")

    def line(self, line: TextLine, x: float, y: float) -> None:
        canvas = self.canvas
        for span in line.spans:
            size = span.size
            base = y
            if span.image:
                high = span.image.height
                low = y + MIDDLE * size - high / 2
                self.image(span.image, x, low)
                x += span.width
                continue
            if span.look.background:
                face_ = span.face
                deep, tall = face_.below * size, (face_.above + face_.below) * size
                canvas.setFillColor(span.look.background)
                canvas.rect(x, base - deep, span.width, tall, 0, 1)
            if span.script:
                base += size * (0.35 if span.script == "super" else -0.12)
                size *= SCRIPT_SIZE
            color = span.look.color or _BLACK
            canvas.setFillColor(color)
            canvas.setFont(span.face.name, size)
            at = x
            for text, wide in span.face.parts(span.text):
                canvas.drawString(at, base, text)
                at += wide * size / 1000
            for on, shift in ((span.look.underline, -0.12), (span.look.strike, 0.25)):
                if on:
                    at = base + shift * size
                    self.rule(
                        Border("solid", size * 0.05, color), x, at, x + span.width, at
                    )
            if span.link and not span.link.startswith("#"):
                area = (x, base - size * 0.2, x + span.width, base + size * 0.8)
                canvas.linkURL(span.link, area)
            x += span.width

    def rule(self, border: Border, x0: float, y0: float, x1: float, y1: float) -> None:
        canvas = self.canvas
        canvas.setStrokeColor(border.color)
        canvas.setLineWidth(border.width)
        dash = _DASHES.get(border.style, ())
        canvas.setDash([d * border.width for d in dash])
        if border.style != "double":
            canvas.line(x0, y0, x1, y1)
            return
        for shift in (-border.width, border.width):
            dx, dy = (0.0, shift) if y0 == y1 else (shift, 0.0)
            canvas.line(x0 + dx, y0 + dy, x1 + dx, y1 + dy)


def _runs(
    parts: Sequence[tuple[float, float, T | None]],
) -> list[tuple[float, float, T]]:
    """Neighbours with the same value as one, without those that have none."""
    out: list[tuple[float, float, T]] = []
    for start, end, value in parts:
        if value is None:
            continue
        if out and out[-1][1] == start and out[-1][2] == value:
            out[-1] = (out[-1][0], end, value)
        else:
            out.append((start, end, value))
    return out
