"""Markdown as GitHub, Quarto and Pandoc read it. One table with bars, no pages.

It is the same text as R's ``backend_md.R`` writes. Markdown has no colours, fonts,
borders or merged cells, so those are left out.
"""

from __future__ import annotations

import base64
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from html import escape
from itertools import groupby

from .._model import PLAIN, Band, Cell, Image, Look, Piece, Row, Table, Text
from .._text import markdown, merge, pieces

_RULE = ["", "----", ""]
_HOLD = "&nbsp;"
_SPACE, _PICTURE = "\x01", "\x02"  # clean() took both out of all text
_BLANK = r"(?:\s|&nbsp;|<br/>)*"
_COLONS = {"left": ":---", "center": ":---:", "right": "---:"}


def render(tables: Sequence[Table]) -> bytes:
    """Sections of one table become one table, with a line above each section."""
    parts = _parts(tables)
    lines = parts[0]
    for part in parts[1:]:
        lines += _RULE + part
    return ("\n".join(lines) + "\n").encode()


def _parts(tables: Sequence[Table]) -> list[list[str]]:
    return [_table(list(group)) for _, group in groupby(tables, _frame)]


def _frame(table: Table) -> object:
    """What sections of one table share. Anything else is a table of its own."""
    if not any(row.kind == "section" for row in table.header):
        return object()
    bands = (table.page_header, table.page_footer)
    return table.titles, table.notes, bands, len(table.widths)


def _table(sections: list[Table]) -> list[str]:
    first = sections[0]
    out: list[str] = []
    if first.page_header:
        out += [*map(_band, first.page_header), *_RULE]
    titles = [(line.text, line.look) for line in first.titles]
    titles += [
        (row.cells[0].text, row.cells[0].look)
        for row in first.header
        if row.kind == "title"
    ]
    if titles:
        out += [""] * first.gaps.title_above
        # A heading is bold by itself.
        out += ["# " + _text(text, replace(look, bold=None)) for text, look in titles]
        # Without titles of our own no gap is set, but a table needs one.
        out += [""] * (first.gaps.title_below if first.titles else 1)
    if first.strips:
        for part in _parts(first.every[1:]):
            out += [*([""] if out and out[-1] else []), *part]
        return out + _end(first)
    if any(row.kind == "figure" for row in first.body):
        return [*out, *_figure(first.body[0].cells[0]), *_end(first)]
    alone = len(sections) == 1 and _is_empty(first)
    if alone and not _headed(first):
        out += [_start(_text(r.cells[0].text, r.cells[0].look)) for r in first.header]
        return [*out, *[""] * bool(first.header), *_words(first), *_end(first)]
    # A page without headings has none that differ from those of the others.
    headed = next((table for table in sections if _headed(table)), first)
    heads = [_labels(t if _headed(t) else headed) for t in sections]
    # A number of subjects for each section stands in the section, not above all.
    same = [_common(column) for column in zip(*heads, strict=True)]
    out += [_bars("<br/>".join(c[:n]) for c, n in zip(heads[0], same, strict=True))]
    out += [_bars(_COLONS[align] for align in _aligns(first))]
    for table, head in zip(sections, heads, strict=True):
        for row in table.header:
            if row.kind == "section":
                out.append(_start(_text(row.cells[0].text, row.cells[0].look)))
        rest = ["<br/>".join(c[n:]) for c, n in zip(head, same, strict=True)]
        out += [_bars(rest)] if any(rest) else []
        gaps = [row for row in table.header if row.kind == "blank"]
        out += [_row(row, len(table.widths)) for row in gaps]
        if alone:
            out += ["", *_words(table)]
        else:
            out += [_row(row, len(table.widths)) for row in table.body]
    return out + _end(first)


def _end(first: Table) -> list[str]:
    """The notes and the lines at the bottom of the page."""
    out: list[str] = []
    if first.notes:
        out += [""] * (1 + first.gaps.notes_above)
        for note in first.notes:
            out += [_start(_text(note.text, note.look)), ""]
        out.pop()
    if first.page_footer:
        out += [*_RULE, *map(_band, first.page_footer)]
    return out


def _figure(cell: Cell) -> list[str]:
    pictures = "".join(_picture(p.image) for p in cell.text if p.image)
    return [f'<div align="{cell.look.align}">{pictures}</div>']


def lines_above(table: Table) -> str:
    """The titles for a file that Quarto makes."""
    lines = "\\\n".join(_text(one.text, one.look) for one in table.titles)
    return f'::: {{style="text-align: center"}}\n{lines}\n:::' if lines else ""


def lines_below(table: Table) -> list[str]:
    """The notes for a file that Quarto makes."""
    return [_start(_text(note.text, note.look)) for note in table.notes]


def figures(tables: Sequence[Table]) -> str:
    """Figures for a file that Quarto makes. Its other formats know no HTML."""
    out = []
    for table in tables:
        image = table.body[0].cells[0].text[0].image
        if image is None:  # A page with notes.
            out.append("\n\n".join(_text(r.cells[0].text, PLAIN) for r in table.body))
            continue
        data = base64.b64encode(image.data).decode("ascii")
        about = _plain(Piece(image.alt)).replace('"', "&quot;")
        out += [
            lines_above(table),
            f"![](data:image/{image.kind};base64,{data})"
            f'{{width={image.width / 72:.2f}in fig-align="center" fig-alt="{about}"}}',
            *lines_below(table),
        ]
    return "\n\n".join(part for part in out if part)


def _is_empty(table: Table) -> bool:
    return table.body[0].kind == "nothing"


def _headed(table: Table) -> bool:
    return any(row.kind != "section" for row in table.header)


def _words(table: Table) -> list[str]:
    """What a page without data says."""
    text = _text(table.body[0].cells[0].text, PLAIN)
    return [f'<div align="center">{text}</div>']


def _band(band: Band) -> str:
    slots = (band.left, band.center, band.right)
    return " | ".join(_text(slot, band.look) for slot in slots)


# ---- rows -------------------------------------------------------------------


def _bars(cells: Iterable[str]) -> str:
    return f"| {' | '.join(cells)} |"


def _labels(table: Table) -> list[list[str]]:
    """The lines above each column. Markdown has one header row only."""
    out: list[list[str]] = [[] for _ in table.widths]
    for row in table.header:
        if row.kind in ("section", "title", "blank"):
            continue
        at = 0
        for cell in row.cells:
            text = _cell(cell, replace(cell.look, bold=None))
            for column in out[at : at + cell.columns]:
                column += text.split("<br/>") if text else []
            at += cell.columns
    return out


def _common(heads: Sequence[Sequence[str]]) -> int:
    """How many lines are the same in all."""
    count = 0
    for lines in zip(*heads, strict=False):
        if len(set(lines)) > 1:
            break
        count += 1
    return count


def _aligns(table: Table) -> list[str]:
    row = next(
        (
            r
            for r in table.body
            if r.kind == "body" and len(r.cells) == len(table.widths)
        ),
        None,
    )
    if row is None:
        return ["left"] * len(table.widths)
    return [cell.look.align or "left" for cell in row.cells]


def _row(row: Row, width: int) -> str:
    if row.kind == "blank":
        return _bars([_HOLD] * width)
    out: list[str] = []
    for cell in row.cells:
        # The text of a merged cell stands in the first one.
        out += [_cell(cell, cell.look), *[""] * (cell.columns - 1)]
    if row.kind == "group":
        out = [text or _HOLD for text in out]
    return _bars(out)


def _cell(cell: Cell, look: Look) -> str:
    # Blanks inside the marks would keep them from acting.
    return _HOLD * 2 * cell.indent + _text(cell.text, look)


# ---- text -------------------------------------------------------------------


def _text(text: Text, around: Look) -> str:
    """Text with marks. Where Markdown would misread the marks, tags are used."""
    if not text:
        return ""
    text = tuple(
        replace(
            p,
            text=_PICTURE if p.image else "1" if p.field else p.text,
            look=replace(merge(around, p.look), font=p.look.font if p.look else None),
            field=None,
        )
        for p in text
    )
    # Blanks at the edge of a line, and all but one inside it, have to be kept.
    whole = "".join(p.text for p in text)
    whole = re.sub(r"(?m)^ +| +$", lambda m: _SPACE * len(m[0]), whole)
    whole = re.sub(r" {2,}", lambda m: _SPACE * (len(m[0]) - 1) + " ", whole)
    at, spaced = 0, []
    for piece in text:
        spaced.append(replace(piece, text=whole[at : at + len(piece.text)]))
        at += len(piece.text)
    out = _marked(spaced, _MARKS)
    if any(marks(p) for p in spaced for _, marks in _KINDS):
        plain = [p for p in spaced if not p.image]
        if len(plain) == len(spaced) and not _reads_back(out, spaced):
            out = _marked(spaced, _TAGS)
    return out


def _joined(text: Sequence[Piece]) -> list[Piece]:
    """Neighbours with the same marks as one piece.

    Signs that act together, such as "<" and "a>", could stand in two of them.
    """
    out: list[Piece] = []
    for piece in text:
        if out and not (piece.image or out[-1].image):
            last = out[-1]
            if all((get(piece) or None) == (get(last) or None) for _, get in _KINDS):
                piece = replace(piece, text=last.text + piece.text)
                out.pop()
        out.append(piece)
    return out


# From the outside in, if two are equally long.
_KINDS: tuple[tuple[str, Callable[[Piece], object]], ...] = (
    ("bold", lambda p: p.look and p.look.bold),
    ("italic", lambda p: p.look and p.look.italic),
    ("strike", lambda p: p.look and p.look.strike),
    ("link", lambda p: p.link),
    ("script", lambda p: p.script),
    ("code", lambda p: p.look and p.look.font == "Courier New"),
)
_MARKS = {
    "bold": "**",
    "italic": "*",
    "strike": "~~",
    "super": "^",
    "sub": "~",
    "code": "`",
}
_TAGS = {
    "bold": "b",
    "italic": "i",
    "strike": "s",
    "super": "sup",
    "sub": "sub",
    "code": "code",
}


def _marked(text: Sequence[Piece], marks: dict[str, str], done: str = "") -> str:
    """Put marks around the longest part that shares a look, then look inside."""
    text = _joined(text)
    out: list[str] = []
    at = 0
    while at < len(text):
        best, end = "", at + 1
        for kind, get in _KINDS:
            value = get(text[at])
            if not value or kind in done:
                continue
            stop = at + 1
            while stop < len(text) and get(text[stop]) == value:
                stop += 1
            if not best or stop > end:
                best, end = kind, stop
        if best:
            inner = _marked(text[at:end], marks, f"{done} {best}")
            out.append(_wrapped(inner, best, text[at], marks))
        else:
            out.append(_plain(text[at], "code" in done and marks is _MARKS))
        at = end
    return "".join(out)


def _wrapped(inner: str, kind: str, piece: Piece, marks: dict[str, str]) -> str:
    found = re.fullmatch(f"({_BLANK})(.*?)({_BLANK})", inner, re.DOTALL)
    assert found is not None
    before, middle, after = found.groups()
    if not middle:
        return inner
    if kind == "link":
        # A bracket, space or bar would end the link or the cell early.
        link = (piece.link or "").replace("(", "%28").replace(")", "%29")
        link = link.replace(" ", "%20").replace("|", "%7C")
        return f"{before}[{middle}]({link}){after}"
    mark = marks[piece.script or "" if kind == "script" else kind]
    if marks is _TAGS:
        return f"{before}<{mark}>{middle}</{mark}>{after}"
    return f"{before}{mark}{middle}{mark}{after}"


def _plain(piece: Piece, code: bool = False) -> str:
    if piece.image:
        return _picture(piece.image)
    if code:
        # Nothing acts in here but the bar of a table.
        return piece.text.replace("|", r"\|").replace(_SPACE, "\u00a0")
    return (
        _escape(piece.text, bool(piece.link))
        .replace(_SPACE, _HOLD)
        .replace("\n", "<br/>")
    )


def _picture(image: Image) -> str:
    data = base64.b64encode(image.data).decode("ascii")
    alt = escape(image.alt).replace("|", "&#124;")
    return (
        f'<img src="data:image/{image.kind};base64,{data}" alt="{alt}" '
        f'width="{image.width * 96 / 72:.0f}">'
    )


def _reads_back(out: str, text: Sequence[Piece]) -> bool:
    """Whether Markdown gives each letter the look it should have."""

    def letters(parts: Iterable[Piece]) -> list[tuple[object, ...]]:
        return [
            (letter, *(get(p) or None for _, get in _KINDS))
            for p in parts
            for letter in p.text
            if not letter.isspace() and letter != _SPACE
        ]

    wanted = [replace(p, link=p.link and p.link.replace(" ", "%20")) for p in text]
    return letters(pieces(markdown(out), "")) == letters(wanted)


def _escape(text: str, link: bool = False) -> str:
    """A backslash before each sign that would act. The rest stays as it is."""
    text = re.sub(r"\\(?![A-Za-z0-9])", r"\\\\", text)
    text = re.sub(r"[|*`]", r"\\\g<0>", text)
    # These act in pairs around a text without blanks, and "~~" always.
    if re.search(r"~~|~(?:[^~\s]|\n)+~", text):
        text = text.replace("~", r"\~")
    if re.search(r"\^(?:[^^\s]|\n)+\^", text):
        text = text.replace("^", r"\^")
    text = re.sub(r"[][]" if link else r"\](?=[(:])", r"\\\g<0>", text)
    text = re.sub(r"(?<![^\W_])_|_(?![^\W_])", r"\\_", text)
    text = re.sub(r"&(?=#?[^\W_]+;)", "&amp;", text)
    return re.sub(r"<(?=[A-Za-z/!?])", "&lt;", text)


def _start(line: str) -> str:
    """Signs that act only at the start of a line, such as ``#``."""
    line = re.sub(r"^(\d{1,9})([.)])(?=\s|$)", r"\1\\\2", line)
    return re.sub(r"^(#{1,6}(?=\s|$)|>|[-+](?=\s|$)|-(?=[- ]+$))", r"\\\1", line)
