"""A table in Excel. One sheet for each report, without pages."""

from __future__ import annotations

import io
import math
import re
from collections.abc import Iterator, Sequence
from dataclasses import replace
from datetime import datetime
from typing import Any

from .._errors import InputError, warn
from .._measure import em
from .._model import (
    PLAIN,
    Band,
    Border,
    Cell,
    Image,
    Line,
    Look,
    Piece,
    Row,
    Script,
    Table,
    Text,
)
from .._text import swapped
from . import above, joined

_SPACES = "\u00a0\u2004\u2007"
"""What lines numbers up below each other."""
_NUMBER = re.compile(
    rf"([{_SPACES}]*)(-?)((?:0|[1-9]\d*|[1-9]\d{{0,2}}(?:,\d{{3}})+)(\.\d+)?)([{_SPACES}]*)"
)
_THOUSANDS = re.compile(r"(?<![\d.,])[1-9]\d{0,2}(?:,\d{3})+(?:\.\d|(?<=,\d{3},\d{3}))")
"""1,234.5 and 1,234,567. In some countries 1,234 alone is a bit more than 1."""
_LINES = {"dashed": 3, "dotted": 4, "double": 6, "dashdot": 9}
_VALIGN = {"top": "top", "middle": "vcenter", "bottom": "bottom"}
_LOOKS = {"font": "font_name", "size": "font_size", "color": "font_color",
          "bold": "bold", "italic": "italic", "underline": "underline",
          "strike": "font_strikeout"}  # fmt: skip
_HIGHEST, _WIDEST = 409.0, 1790
"""The most that Excel allows: points of a row and pixels of a column."""
_LONG = 30
"""Rows. The headers of a longer table stay in view."""


def render(tables: Sequence[Table]) -> bytes:
    """Each table on a sheet of its own."""
    import xlsxwriter

    out = io.BytesIO()
    book = xlsxwriter.Workbook(out, {"in_memory": True})
    # A fixed date, so that the same table gives the same file.
    made = datetime(1980, 1, 1)
    book.set_properties({"title": tables[0].name, "created": made})
    formats: dict[object, Any] = {}
    names: set[str] = {"history"}
    for table in tables:
        _Sheet(book, formats, book.add_worksheet(_name(table, names)), table)
    book.close()
    return out.getvalue()


_TABLE_NUMBER = re.compile(
    r"((?i:table|figure|listing)\s+[A-Za-z]?\d+([.-]\w+)*"
    r"|[^\W\d]+\s+\d+(([.-]\w+)+|(?=\s*($|[:.]))))(\s[A-Z](?=\s*($|[:.])))?"
)
"""The number of a table at the beginning of its title: ``Table 14.1.1 A``, ``Tabelle
14.1.2``, ``Abbildung 3:``. Not ``Top 10 events``."""
_LONG_NUMBER = 20
"""Letters. A longer number leaves no room for the value of the page."""


def _name(table: Table, taken: set[str]) -> str:
    """``Table 14.1.2 F``, or the first title, as far as Excel takes it."""
    figure = any(row.kind == "figure" for row in table.body)
    said = table.sheet or table.name
    number = _TABLE_NUMBER.match(table.name) if table.sheet else None
    if number and len(number[0]) <= _LONG_NUMBER:
        said = f"{number[0]} {said}"
    said = " ".join(re.sub(r"[\[\]:*?/\\\x00-\x1f]", " ", said).split())
    said = said.strip("' ") or ("Figure" if figure else "Table")
    count = 1
    while True:
        end = f" ({count})" if count > 1 else ""
        most = 31 - len(end)
        name = said
        if len(said) > most:
            cut = said[: most + 1].rpartition(" ")[0]
            name = (cut if len(cut) > most / 2 else said[:most]).rstrip("' ")
        if (name + end).lower() not in taken:
            taken.add((name + end).lower())
            return name + end
        count += 1


class _Sheet:
    def __init__(
        self, book: Any, formats: dict[object, Any], sheet: Any, table: Table
    ) -> None:
        self.book, self.formats, self.sheet = book, formats, sheet
        self.table = table
        self.thousands = {*table.thousands}
        """The columns whose commas part the thousands."""
        self.at = 0
        """The next row."""
        for i, width in enumerate(self.table.widths):
            sheet.set_column_pixels(i, i, min(_WIDEST, round(width * 96)))
        self.label = True
        """A label such as 2026 is text."""
        head = self.rows([*_head(table)])
        self.label = False
        for row in table.body:
            at = 0
            for cell in row.cells:
                if _THOUSANDS.search(self.point(cell.plain, at)):
                    self.thousands.add(at)
                at += cell.columns
        gapless = [row for row in table.body if row.kind != "blank"]
        self.rows(gapless if table.repeated else table.body)
        blank = [Line(())] * table.gaps.notes_above if table.notes else []
        self.rows([_as_row(x, table) for x in [*blank, *table.notes]])
        self.paper(table)
        if head:
            sheet.repeat_rows(0, head - 1)
            if len(table.body) > _LONG:
                sheet.freeze_panes(head, 0)
        # A text such as "001" is meant as text.
        sheet.ignore_errors({"number_stored_as_text": f"A1:XFD{max(1, self.at)}"})

    def paper(self, table: Table) -> None:
        page, sheet = table.page, self.sheet
        sheet.hide_gridlines(2)
        if page.orientation == "landscape":
            sheet.set_landscape()
        sheet.set_paper(9 if page.size == "a4" else 1)
        top, right, bottom, left = page.margins
        sheet.set_margins(left, right, top, bottom)
        sheet.center_horizontally()
        sheet.fit_to_pages(1, 0)
        for put, bands in (
            (sheet.set_header, table.page_header),
            (sheet.set_footer, table.page_footer),
        ):
            if said := _edge(bands, page.font, page.font_size):
                put(said)
        fields = {
            part.field
            for band in (*table.page_header, *table.page_footer)
            for side in (band.left, band.center, band.right)
            for part in side
        }
        # Else Excel goes on counting when it prints all sheets.
        if "table_page" in fields and "page" not in fields:
            sheet.set_start_page(1)

    # ---- rows ---------------------------------------------------------------

    def rows(self, rows: Sequence[Row]) -> int:
        """Write them. The number of the row after them."""
        heights = [self.height(row) for row in rows]
        for i, row in enumerate(rows):
            for cell, wide in self.placed(row):
                if cell.rows > 1:  # The last row makes room for a cell over several.
                    last = i + cell.rows - 1
                    more = self.needs(cell, wide) - sum(heights[i : last + 1])
                    heights[last] += max(0.0, more)
        for row, height in zip(rows, heights, strict=True):
            self.row(row, height)
        return self.at

    def placed(self, row: Row) -> Iterator[tuple[Cell, float]]:
        """The cells with the width of their columns in points."""
        at = 0
        for cell in row.cells:
            yield cell, sum(self.table.widths[at : at + cell.columns]) * 72
            at += cell.columns

    def height(self, row: Row) -> float:
        least = _high(self.table.page.font_size)
        needs = (self.needs(c, wide) for c, wide in self.placed(row) if c.rows == 1)
        return max(row.height or 0.0, least, *needs)

    def needs(self, cell: Cell, wide: float) -> float:
        look, page = cell.look, self.table.page
        size = look.size or page.font_size
        images = [p.image.height + 4 for p in cell.text if p.image]
        pads = (look.pad_top or 0) + (look.pad_bottom or 0)
        if look.rotate:
            lines = cell.plain.split("\n")
            text = max(self.width(x, look) for x in lines)
        else:
            text = self.lines(cell, wide) * _high(size)
        return max([text + pads, *images])

    def width(self, text: str, look: Look) -> float:
        page = self.table.page
        wide = em(text, look.font or page.font, bool(look.bold), bool(look.italic))
        return wide * (look.size or page.font_size) / 1000

    def lines(self, cell: Cell, wide: float) -> int:
        """How many lines the text needs, broken between words as Excel does."""
        look, page = cell.look, self.table.page
        side, size = page.pad_side, look.size or page.font_size
        room = wide - (side if look.pad_left is None else look.pad_left)
        room -= side if look.pad_right is None else look.pad_right
        room -= cell.indent * self.table.indent
        if any(p.look and p.look.bold for p in cell.text):
            look = replace(look, bold=True)
        many = 0
        for line in cell.plain.split("\n"):
            many, used = many + 1, 0.0
            for word in re.findall(r" *[^ ]+", line):
                width = self.width(word, look)
                if used and used + width > room + 0.01:
                    many, used = many + 1, 0.0
                    width = self.width(word.strip(), look)
                # A word that is wider than the cell goes on in the next line.
                many += max(0, math.ceil((width - 0.01) / max(room, size)) - 1)
                used += width
        return many

    def row(self, row: Row, height: float) -> None:
        if row.kind == "figure":
            self.figure(row, height)
            return
        self.sheet.set_row(self.at, min(_HIGHEST, round(height, 2)))
        column = 0
        for cell, wide in self.placed(row):
            if cell.rows:
                self.cell(cell, wide, column, row.kind == "body" and not self.label)
            column += cell.columns
        self.at += 1

    def figure(self, row: Row, height: float) -> None:
        """A picture can be higher than a row of Excel, so it lies over several."""
        parts = math.ceil(height / 400)
        for i in range(parts):
            self.sheet.set_row(self.at + i, round(height / parts, 2))
        for cell, wide in self.placed(row):
            self.pictures(cell, wide, 0)
        self.at += parts

    # ---- cells --------------------------------------------------------------

    def point(self, text: str, column: int) -> str:
        """The text with a decimal point, which Excel prints as its user wants it."""
        return swapped(text) if column in self.table.commas else text

    def cell(self, cell: Cell, wide: float, column: int, body: bool) -> None:
        at, sheet = self.at, self.sheet
        look, runs = _runs(cell)
        said = {**self.around(cell, wide), **self.letters(look)}
        plain = "".join(text for text, _, _ in runs)
        number = None
        if body and len(runs) == 1:
            number = _NUMBER.fullmatch(self.point(plain, column))
        if number and "," in number[3] and column not in self.thousands:
            number = None
        if number and not runs[0][2] and _is_exact(number):
            said["num_format"] = _pattern(number)
            said.pop("text_wrap", None)
        else:
            number = None
        style = self.format(said)
        if cell.columns > 1 or cell.rows > 1:
            to = at + cell.rows - 1, column + cell.columns - 1
            done = sheet.merge_range(at, column, *to, "", style)
            self.check(done)
        link = next((p.link for p in cell.text if p.link), None)
        if number:
            done = sheet.write_number(at, column, _value(number), style)
        elif not plain.strip(_SPACES + " "):
            done = sheet.write_blank(at, column, None, style)
        elif link and re.match(r"(https?|ftp|mailto):", link) and len(link) < 2000:
            done = sheet.write_url(at, column, link, style, plain)
        elif len(runs) == 1 and not runs[0][2]:
            done = sheet.write_string(at, column, plain, style)
        else:
            parts: list[Any] = []
            for text, own, script in runs:
                props = self.letters(own)
                if script:
                    props["font_script"] = 1 if script == "super" else 2
                parts += [self.format(props), text]
            if len(runs) == 1:  # Excel takes at least two parts.
                parts += [self.format(self.letters(look)), "\u200b"]
            done = sheet.write_rich_string(at, column, *parts, style)
        self.check(done)
        self.pictures(cell, wide, column)

    def check(self, done: int) -> None:
        """What Excel does not take is left out without a word, so say it."""
        if done == -2:
            raise InputError("A cell of an Excel file holds at most 32,767 letters.")
        if done == -1:
            raise InputError(
                "The table is too large for an Excel file: a sheet has at most "
                "1,048,576 rows and 16,384 columns."
            )

    def around(self, cell: Cell, wide: float) -> dict[str, Any]:
        look = cell.look
        side = look.align or "left"
        out: dict[str, Any] = {
            "align": side,
            "valign": _VALIGN[look.valign or "top"],
        }
        if cell.indent and side != "center":
            out["indent"] = cell.indent
        if look.rotate:
            out["rotation"] = 90 if look.rotate == 90 else -90
        elif "\n" in cell.plain or self.lines(cell, wide) > 1:
            out["text_wrap"] = True
        if look.background:
            out |= {"bg_color": look.background, "pattern": 1}
        for name in ("top", "bottom", "left", "right"):
            if border := getattr(look, f"border_{name}"):
                out |= {name: _line(border), f"{name}_color": border.color}
        return out

    def letters(self, look: Look) -> dict[str, Any]:
        page = self.table.page
        look = replace(
            look, font=look.font or page.font, size=look.size or page.font_size
        )
        return {
            key: value for name, key in _LOOKS.items() if (value := getattr(look, name))
        }

    def format(self, said: dict[str, Any]) -> Any:
        """The same look is one format in the file."""
        key = tuple(sorted(said.items()))
        if key not in self.formats:
            self.formats[key] = self.book.add_format(said)
        return self.formats[key]

    def pictures(self, cell: Cell, wide: float, column: int) -> None:
        images = [p.image for p in cell.text if p.image]
        free = wide - sum(image.width for image in images)
        left = {"left": 0.0, "right": free}.get(cell.look.align or "left", free / 2)
        for image in images:
            across, down = _dots(image)
            done = self.sheet.insert_image(
                self.at,
                column,
                f"picture.{image.kind}",
                {
                    "image_data": io.BytesIO(image.data),
                    "x_scale": image.width / 72 / across,
                    "y_scale": image.height / 72 / down,
                    "x_offset": max(0, round(left / 72 * 96)),
                    "y_offset": 2,
                    "description": image.alt,
                },
            )
            self.check(done or 0)
            left += image.width


def _high(size: float) -> float:
    """The height of a line, as Excel gives it to letters of this size."""
    return size * 4 / 3


def _as_row(line: Line | Row, table: Table) -> Row:
    if isinstance(line, Row):
        return line
    return Row((Cell(line.text, line.look, len(table.widths)),))


def _head(table: Table) -> Iterator[Row]:
    """All above the body."""
    rows = [_as_row(line, table) for line in above(table)]
    while rows and not rows[0].cells[0].text:
        rows.pop(0)
    yield from rows
    yield from (row for row in table.header if row.kind != "section")


def _line(border: Border) -> int:
    if border.style != "solid":
        return _LINES[border.style]
    return 1 if border.width <= 1 else 2 if border.width <= 2 else 5


def _runs(cell: Cell) -> tuple[Look, list[tuple[str, Look, Script | None]]]:
    """The look of the cell, and its text in pieces that look alike.

    The spaces that line numbers up have no look of their own.
    """
    pieces = [Piece("1") if p.field else p for p in cell.text if not p.image]
    full = [p for p in pieces if p.text.strip(_SPACES)]
    one = full[0] if len({(p.look, p.script, p.link) for p in full}) == 1 else None
    if one:
        pieces = [replace(one, text="".join(p.text for p in pieces))]
    runs = [
        (p.text, _over(cell.look, p.look or PLAIN, bool(p.link)), p.script)
        for p in joined(tuple(pieces))
        if p.text
    ]
    return (runs[0][1] if len(runs) == 1 else cell.look), runs


def _over(look: Look, own: Look, link: bool) -> Look:
    if link:
        own = replace(own, color=own.color or "#0563C1", underline=True)
    said = {n: v for n in _LOOKS if (v := getattr(own, n)) is not None}
    return replace(look, **said)


def _value(number: re.Match[str]) -> float:
    return float(number[2] + number[3].replace(",", ""))


def _is_exact(number: re.Match[str]) -> bool:
    """Does Excel show this number as it is printed? It keeps 15 digits."""
    digits = re.sub("[.,]", "", number[3]).lstrip("0")
    return len(digits) <= 15 and not (number[2] and not _value(number))


def _pattern(number: re.Match[str]) -> str:
    """The number format: its decimals, and the spaces that line it up."""
    before, minus, whole, decimals, after = number.groups()
    digits = "#,##0" if "," in whole else "0"
    digits += "." + "0" * (len(decimals) - 1) if decimals else ""
    left, right = (f'"{space}"' if space else "" for space in (before, after))
    shown = f"{left}{digits}{right}"
    # Without a second part, Excel puts the minus before the spaces.
    return f"{shown};{left}-{digits}{right}" if minus and before else shown


def _edge(bands: Sequence[Band], font: str, size: float) -> str:
    """The page header or footer in the words of Excel."""

    def text(part: Text) -> str:
        # Excel prints a sheet, which is one table, with numbers of its own.
        codes = {"page": "&P", "table_page": "&P", "pages": "&N", "table_pages": "&N"}
        return "".join(
            codes[p.field] if p.field else p.text.replace("&", "&&") for p in part
        )

    def every(letters: str) -> str:
        return "".join(
            f"&{side}{letters}{said}"
            for side, name in (("L", "left"), ("C", "center"), ("R", "right"))
            if (said := "\n".join(text(getattr(b, name)) for b in bands).strip("\n"))
        )

    # The size stands first: before a text such as "14.1" it would read "914.1".
    for letters in (f'&{round(size)}&"{font},Regular"', ""):
        if len(said := every(letters)) <= 255:
            return said
    warn("Excel takes at most 255 letters in a page header or footer. It is left out.")
    return ""


def _dots(image: Image) -> tuple[float, float]:
    """The size in inches that Excel gives to the picture by itself."""
    from PIL import Image as Picture

    with Picture.open(io.BytesIO(image.data)) as opened:
        across, down = opened.info.get("dpi", (96, 96))
        return opened.width / (across or 96), opened.height / (down or 96)
