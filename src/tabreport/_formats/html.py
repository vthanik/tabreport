"""Write the finished table as HTML: for notebooks, Quarto and web pages.

Every look stands in a ``style`` attribute. Notebooks and Quarto drop or change
style sheets, but they keep these.
"""

from __future__ import annotations

import base64
import re
from collections.abc import Mapping, Sequence
from dataclasses import replace
from html import escape
from zlib import crc32

from .._measure import FAMILIES, SYSTEM, family, generic, widest_word
from .._model import (
    BESIDE,
    Border,
    Cell,
    Image,
    Line,
    Look,
    Page,
    Piece,
    Row,
    Table,
    Text,
)
from . import above, beyond, inset
from .html_headers import Headers, Marks, plain
from .html_pages import Pages, Part, around

_GENERIC = {"sans": "sans-serif", "serif": "serif", "mono": "monospace"}
_SIDES = ("top", "right", "bottom", "left")
_FLEX = {"left": "flex-start", "top": "flex-start"}
_FLEX |= {"right": "flex-end", "bottom": "flex-end"}
_FLEX |= {"center": "center", "middle": "center"}
_OWN_WIDTH = "width:auto;table-layout:auto;"
_SIDES_FREE = {
    "left": "0 auto minmax(0,1fr)",
    "center": "minmax(0,1fr) auto minmax(0,1fr)",
    "right": "minmax(0,1fr) auto 0",
}
"""The table with the free room of the page beside it, as the columns of a grid."""
_NAME = "\0"
"""Stands for the start of each id until the whole HTML is known. No text has it."""
_TITLES = "caption-side:top;padding:0;color:inherit;text-align:inherit"


def render(tables: Sequence[Table]) -> bytes:
    """A page of its own, which needs no other file."""
    name = tables[0].name or "Table"
    return (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{escape(name)}</title>\n</head>\n"
        f'<body style="margin:24px;background:#FFFFFF">\n{_named(tables, "t")}\n'
        "</body>\n</html>\n"
    ).encode()


def fragment(tables: Sequence[Table], converted: bool = False) -> str:
    """The tables alone, to stand in another page.

    ``converted``: Quarto makes another format out of it. That loses space inside
    cells and gives a caption its own look, so indents become spaces and titles
    rows.
    """
    html = _named(tables, _NAME, converted)
    # The other page may hold more tables. Another text or look gives other ids, and
    # the same program the same ones, so that a notebook does not change each time.
    return html.replace(_NAME, f"t{crc32(html.encode()):08x}-")


def _named(tables: Sequence[Table], name: str, converted: bool = False) -> str:
    """``name``: the start of each id."""
    return "\n".join(
        _table(table, converted, i > 0, f"{name}{i}") for i, table in enumerate(tables)
    )


def by_page(tables: Sequence[Table], pages: Pages) -> str:
    """The tables with buttons to turn the pages. Only for a screen."""
    many = len(tables) > 1
    inner = "\n".join(
        _table(table, False, i > 0, f"{pages.name}t{i}", parts, many)
        for i, (table, parts) in enumerate(zip(tables, pages.tables, strict=True))
    )
    lasts = (table.body[len(table.body) - table.foot - 1] for table in tables)
    lines = (row.cells[0].look.border_bottom for row in lasts)
    line = next(filter(None, lines), None)
    return around(pages, inner, _border(line) if line else "")


def _table(
    table: Table,
    converted: bool,
    below: bool,
    name: str,
    pages: Sequence[Part] = (),
    many: bool = False,
) -> str:
    if table.strips:
        return _several(table, converted, below, name)
    page = table.page
    figure = any(row.kind == "figure" for row in table.body)
    font = _of_page(page)
    # White like paper, so that it can be read in a dark notebook.
    # A table that is too wide can be moved sideways, but shows no bar for it.
    box = (
        "overflow-x:auto;scrollbar-width:none;"
        f"background:#FFFFFF;color:#000000;padding:4px;{font}"
    )
    if below:  # Else its title touches the table before it.
        box = f"margin-top:3em;{box}"
    if figure:  # As wide as on paper, or less if the screen has less room.
        box += f";max-width:{page.available:g}in;margin-left:auto;margin-right:auto"
    margin = {"left": "0 auto 0 0", "right": "0 0 0 auto"}.get(table.place, "0 auto")
    # marimo makes a table a block, which then stands on the left.
    look = (
        f"display:table;border-collapse:collapse;border:0;margin:{margin};"
        f"{'width:100%;table-layout:fixed;' if figure else _OWN_WIDTH}"
        f"background:#FFFFFF;color:#000000;line-height:1.2;{font}"
    )
    columns = "".join(f'<col style="width:{width:.3f}in">' for width in _widths(table))
    lines = [
        Line(row.cells[0].text, row.cells[0].look) if isinstance(row, Row) else row
        for row in above(table, table.panel > 0)
    ]
    if table.gaps.title_above and lines:
        del lines[: table.gaps.title_above if table.titles else 0]
    caption = wider = ""
    header = [row for row in table.header if row.kind != "section"]
    body = table.body
    if converted:
        titles = (Row((Cell(x.text, x.look, len(table.widths)),)) for x in lines)
        header = [_spaced(row) for row in (*titles, *header)]
        body = tuple(map(_spaced, body))
    elif any(beyond(table, line) for line in lines):
        wider = "".join(_line(line, _across(table, line)) for line in lines)
    elif lines:
        caption = "".join(_line(line) for line in lines)
        caption = f'<caption style="{_TITLES}">{caption}</caption>'
    short = not converted
    heard = Headers(table, header, name)
    if converted:
        # Another tool would print the row labels bold.
        top = [plain(row, "td" if row.kind == "blank" else "th") for row in header]
    else:
        top = [heard.top(y) for y in range(len(header))]
    head = "".join(
        _row(row, table, marks, short and inset(row))
        for row, marks in zip(header, top, strict=True)
    )
    if figure:
        inner = f"<tbody>{''.join(_figure(row.cells[0]) for row in body)}</tbody>"
    elif converted:
        inner = (
            f"<tbody>{''.join(_row(row, table, plain(row)) for row in body)}</tbody>"
        )
    else:
        inner = _parts(table, pages, heard) if pages else _body(table, heard)
    notes = _notes(table)
    parts = [caption, "" if figure else f"<colgroup>{columns}</colgroup>"]
    parts += [f'<thead style="border:0;">{head}</thead>'] if head else []
    parts.append(inner)
    parts += [f"<tfoot>{notes}</tfoot>"] if notes else []
    # Quarto would put its own look on a table that it reads.
    alone = "" if converted else ' data-quarto-disable-processing="true"'
    if wider:  # A caption cannot be wider than its table, so these stand above it.
        alone += f' aria-label="{escape(table.about)}"' if table.about else ""
        look += ";grid-column:2"
    names = " ".join(("tabreport", *(part.name for part in pages if many)))
    inner = f'<table{alone} style="{look}">{"".join(parts)}</table>'
    if wider:
        grid = f"display:grid;grid-template-columns:{_SIDES_FREE[table.place]}"
        inner = f'<div style="{grid};line-height:1.2">{wider}{inner}</div>'
    out = f'<div class="{names}" style="{box}">{inner}</div>'
    # For PDF, Quarto takes no border for a black one.
    return re.sub(r"(?<=[;\"])border:0;", "", out) if converted else out


def _several(table: Table, converted: bool, below: bool, name: str) -> str:
    """The parts of a page. Those beside each other go below each other on a phone."""
    page = table.page
    font = _of_page(page)
    box = (
        f"max-width:{page.available:g}in;margin:{'3em' if below else '0'} auto 0;"
        f"background:#FFFFFF;color:#000000;line-height:1.2;{font}"
    )
    lines = [row for row in above(table) if isinstance(row, Line)]
    if table.titles:
        del lines[: table.gaps.title_above]
    out = [_line(line) for line in lines]
    for i, strip in enumerate(table.strips):
        out += [_line(Line(()))] * strip.gap
        inside = [
            _table(one, converted, False, f"{name}-{i}-{k}")
            for k, one in enumerate(strip.tables)
        ]
        if len(inside) > 1:
            boxes = "".join(map(_beside, strip.tables, inside))
            side = _FLEX[strip.tables[0].place]
            look = f"display:flex;flex-wrap:wrap;gap:{BESIDE}in;justify-content:{side}"
            inside = [f'<div style="{look}">{boxes}</div>']
        out += inside
    if table.notes:
        look = "border-collapse:collapse;border:0;margin:0;width:100%;color:#000000"
        inner = f"<tbody>{_notes(table)}</tbody>"
        out.append(f'<table style="{look};{font}">{inner}</table>')
    return f'<div class="tabreport" style="{box}">{"".join(out)}</div>'


def _beside(table: Table, inner: str) -> str:
    """A part in its place. A table is as wide as its text.

    That can be more than on paper, so a picture gives up some of its width before it
    goes below the table.
    """
    look = "max-width:100%"
    if table.body[0].kind == "figure":
        wide = table.page.available
        side = table.body[0].cells[0].look.valign or "top"
        look = (
            f"flex:1 1 {0.85 * wide:.3f}in;max-width:min({wide:.3f}in,100%);"
            f"align-self:{_FLEX[side]}"
        )
    return f'<div style="{look}">{inner}</div>'


def _widths(table: Table) -> list[float]:
    """The columns with room for the lines beside them.

    A browser takes that room from the text: half of a line stands in the column on
    each side of it.
    """
    lines = [0.0] * (len(table.widths) + 1)
    for row in (*table.header, *table.body):
        at = 0
        for cell in row.cells:
            for edge, border in (
                (at, cell.look.border_left),
                (at + cell.columns, cell.look.border_right),
            ):
                if border:
                    lines[edge] = max(lines[edge], _thick(border))
            at += cell.columns
    return [
        width + (left + right) / 2 / 72
        for width, left, right in zip(table.widths, lines, lines[1:], strict=False)
    ]


def _body(table: Table, heard: Headers) -> str:
    """The body, with each outer group in a part of its own."""
    parts: list[list[str]] = [[]]
    for y, row in enumerate(table.body):
        if row.kind == "group" and not row.heads and parts[-1]:
            parts.append([])
        parts[-1].append(_row(row, table, heard.body(y)))
    return "".join(f"<tbody>{''.join(part)}</tbody>" for part in parts)


def _parts(table: Table, pages: Sequence[Part], heard: Headers) -> str:
    """The body, with the rows of each page in a part of their own.

    A page starts with the labels that are still open, and without an empty line.
    """
    out = []
    for part in pages:
        rows = table.body[part.start : part.stop]
        gaps = 0
        while part.start and rows[gaps].kind == "blank":
            gaps += 1
        top = part.start + gaps
        labels, ids = heard.again(top)
        inner = [
            _row(row, table, marks, mark="again")
            for row, marks in zip(rows[gaps].under, labels, strict=True)
        ]
        if part.start and (first := rows[gaps].first):
            inner.append(_row(first, table, heard.body(top, ids, first), mark="again"))
            gaps += 1
        for y, row in enumerate(rows):
            mark = "gap" if y < gaps else ""
            inner.append(_row(row, table, heard.body(part.start + y, ids), mark=mark))
        cut = "" if part is pages[-1] else " trp-cut"
        out.append(f'<tbody class="{part.name}{cut}">{"".join(inner)}</tbody>')
    if table.foot:
        foot = "".join(
            _row(row, table, plain(row)) for row in table.body[-table.foot :]
        )
        out.append(f'<tbody class="trp-on">{foot}</tbody>')
    return "".join(out)


def _figure(cell: Cell) -> str:
    """A picture that gets smaller on a small screen, and keeps its shape."""
    pictures = "".join(_image(p.image, True) for p in cell.text if p.image)
    look = f"padding:0;border:0;text-align:{cell.look.align}"
    return f'<tr style="background:none"><td style="{look}">{pictures}</td></tr>'


def _spaced(row: Row) -> Row:
    """Indents as spaces that stay."""
    cells = (
        replace(c, indent=0, text=(Piece("\u00a0" * 2 * c.indent), *c.text))
        if c.indent
        else c
        for c in row.cells
    )
    return replace(row, cells=tuple(cells))


def _notes(table: Table) -> str:
    if not table.notes:
        return ""
    lines = [*[Line(())] * table.gaps.notes_above, *table.notes]
    text = "".join(
        _line(replace(n, look=replace(n.look, border_top=None, border_bottom=None)))
        for n in lines
    )
    look = {"padding": "3px 0 0", "border": "0", "text-align": "left"}
    for side, border in (
        ("top", table.notes[0].look.border_top),
        ("bottom", table.notes[-1].look.border_bottom),
    ):
        if border:
            look[f"border-{side}"] = _border(border)
    return (
        f'<tr style="background:none"><td headers="" colspan="{len(table.widths)}" '
        f'style="{_css(look)}">{text}</td></tr>'
    )


def _across(table: Table, line: Line) -> dict[str, str]:
    """A title beside and above its table, as wide as on paper or as the screen."""
    start, end = table.title_room(line.look)
    first = 2 if start == table.start else 1
    last = 3 if end == table.start + table.edges[-1] else 4
    side = {(2, 4): "start", (1, 3): "end"}.get(
        (first, last), {"left": "start", "right": "end"}.get(table.place, "center")
    )
    return {
        "grid-column": f"{first}/{last}",
        "justify-self": side,
        "width": "100%",
        "max-width": f"{(end - start) / 1440:g}in",
        "overflow-wrap": "anywhere",
    }


def _line(line: Line, place: Mapping[str, str] = {}) -> str:
    look = {"min-height": "1.2em", "white-space": "pre-wrap", **place}
    look |= _look(line.look)
    look.setdefault("text-align", "left")
    return f'<div style="{_css(look)}">{_text(line.text, line.look)}</div>'


def _row(
    row: Row, table: Table, marks: Marks, short: bool = False, mark: str = ""
) -> str:
    """One row. ``marks``: the tag and the attributes of each cell.

    ``mark``: "again" is a row that only a page has, and "gap" one that a page does
    not start with.
    """
    cells = "".join(
        _cell(cell, row, table, one, short)
        for cell, one in zip(row.cells, marks, strict=True)
        if cell.rows > 0
    )
    name = f'class="trp-{mark}" ' if mark else ""
    look = "background:none;display:none" if mark == "again" else "background:none"
    return f'<tr {name}style="{look}">{cells}</tr>'


def _cell(
    cell: Cell, row: Row, table: Table, mark: tuple[str, str], short: bool
) -> str:
    (tag, says), own = mark, cell.look
    side = table.page.pad_side
    pads = [
        1.0 if own.pad_top is None else own.pad_top,
        side if own.pad_right is None else own.pad_right,
        1.0 if own.pad_bottom is None else own.pad_bottom,
        (side if own.pad_left is None else own.pad_left) + cell.indent * table.indent,
    ]
    look = {
        # marimo gives labels the colour of its page: white, in the dark.
        **({"color": "#000000"} if tag == "th" else {}),
        "padding": " ".join(f"{pad:g}pt" for pad in pads),
        "border": "0",
        "text-align": "left",
        "vertical-align": "top",
        "font-weight": "normal",
        "white-space": "pre-wrap",
        **_look(own),
    }
    if _too_long(cell, table.page):
        look["overflow-wrap"] = "anywhere"
    if row.height:
        look["height"] = f"{row.height:g}pt"
    elif row.height is None and (row.kind == "blank" or not cell.text):
        look["height"] = "1.2em"
    spans = f' colspan="{cell.columns}"' if cell.columns > 1 else ""
    spans += f' rowspan="{cell.rows}"' if cell.rows > 1 else ""
    text = _text(cell.text, own)
    if cell.room and own.align == "center" and cell.plain.strip():
        if cell.text[0].script and not cell.text[0].text.strip():
            # The room before a number with a mark: here all numbers begin at the left.
            text = _text(cell.text[1:], own)
        # Numbers that line up stay on one line, however narrow the window.
        room = f"display:inline-block;min-width:{cell.room:g}ch;text-align:left"
        room += ";white-space:pre"
        text = f'<span style="{room}">{text}</span>'
    if short and cell.rows == 1 and own.border_bottom:
        # As wide as the room for the text, so that it touches no line beside it.
        line = {"border-bottom": look.pop("border-bottom")}
        line["padding-bottom"] = f"{pads[2]:g}pt"
        look["padding"] = " ".join(f"{pad:g}pt" for pad in (*pads[:2], 0, pads[3]))
        look["vertical-align"] = "bottom"
        text = f'<div style="{_css(line)}">{text}</div>'
    return f'<{tag}{spans}{says} style="{_css(look)}">{text}</{tag}>'


def _too_long(cell: Cell, page: Page) -> bool:
    """A word that is wider than the page breaks, as in a file."""
    own = cell.look
    size, most = own.size or page.font_size, page.available * 72 * 1000
    if len(cell.plain) * size * 1200 < most:  # No letter is wider than that.
        return False
    font = own.font or page.font, bool(own.bold), bool(own.italic)
    return widest_word([cell.plain], *font) * size > most


# ---- looks ------------------------------------------------------------------


def _css(look: dict[str, str]) -> str:
    return ";".join(f"{name}:{value}" for name, value in look.items())


_SYSTEM = (
    "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Oxygen,Ubuntu,Cantarell,"
    "'Noto Sans','Liberation Sans','Helvetica Neue',Arial,sans-serif"
)
"""The first that the computer has: of a Mac, of Windows, then of Linux."""


def _of_page(page: Page) -> str:
    look = {"font-family": _font(page.font), "font-size": f"{page.font_size:g}pt"}
    if page.font == SYSTEM or not generic(page.font):
        # All digits get the same width, so numbers line up.
        look["font-variant-numeric"] = "tabular-nums"
    return _css(look)


def _font(font: str) -> str:
    if font == SYSTEM:
        return _SYSTEM
    known = generic(font)
    if known is None:
        return f"'{font}',{_GENERIC[family(font)]}"
    kind = known[1]
    names = dict.fromkeys((font, *FAMILIES[kind]))
    quoted = (f"'{name}'" if " " in name else name for name in names)
    return ",".join((*quoted, _GENERIC[kind]))


def _thick(border: Border) -> float:
    # CSS counts both lines and the gap of a double one.
    width = border.width * 3 if border.style == "double" else border.width
    # Browsers do not draw a line that is thinner than one pixel.
    return max(width, 0.75)


def _border(border: Border) -> str:
    # CSS has no line of dashes and dots.
    style = "dashed" if border.style == "dashdot" else border.style
    return f"{_thick(border):g}pt {style} {border.color}"


def _look(look: Look) -> dict[str, str]:
    out = _run(look)
    if look.background:
        out["background-color"] = look.background
    if look.align:
        out["text-align"] = look.align
    if look.valign:
        out["vertical-align"] = look.valign
    if look.rotate:
        out["writing-mode"] = "sideways-lr" if look.rotate == 90 else "vertical-rl"
    for side in _SIDES:
        if border := getattr(look, f"border_{side}"):
            out[f"border-{side}"] = _border(border)
    return out


def _run(look: Look) -> dict[str, str]:
    """What a look says about text."""
    out = {}
    if look.font:
        out["font-family"] = _font(look.font)
    if look.size:
        out["font-size"] = f"{look.size:g}pt"
    if look.color:
        out["color"] = look.color
    if look.bold is not None:
        out["font-weight"] = "bold" if look.bold else "normal"
    if look.italic is not None:
        out["font-style"] = "italic" if look.italic else "normal"
    lines = [
        name
        for name, on in (("underline", look.underline), ("line-through", look.strike))
        if on
    ]
    if lines:
        out["text-decoration"] = " ".join(lines)
    return out


# ---- text -------------------------------------------------------------------


def _text(text: Text, look: Look) -> str:
    return "".join(_piece(piece, look) for piece in text)


def _piece(piece: Piece, around: Look) -> str:
    if piece.image:
        return _image(piece.image)
    out = escape(piece.text).replace("\n", "<br>")
    if piece.look is not None:
        own = _run(piece.look)
        if piece.look.background:
            own["background-color"] = piece.look.background
        if piece.look.underline is False and around.underline:
            # A line under the cell also runs under its parts.
            own["display"] = "inline-block"
            own["text-decoration"] = "none"
        if own:
            out = f'<span style="{_css(own)}">{out}</span>'
    if piece.script:
        tag = "sup" if piece.script == "super" else "sub"
        out = f'<{tag} style="font-size:65%;line-height:0">{out}</{tag}>'
    if piece.link:
        out = f'<a href="{escape(piece.link)}">{out}</a>'
    return out


def _image(image: Image, fluid: bool = False) -> str:
    data = base64.b64encode(image.data).decode("ascii")
    high = "auto;max-width:100%" if fluid else f"{image.height:g}pt"
    size = f"width:{image.width:g}pt;height:{high};vertical-align:middle"
    return (
        f'<img src="data:image/{image.kind};base64,{data}" alt="{escape(image.alt)}" '
        f'style="{size}">'
    )
