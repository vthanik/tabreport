"""Write the finished table as RTF.

Word breaks the pages, except for those that begin with what stands once in a group.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import replace
from itertools import accumulate
from textwrap import wrap

from .._measure import FAMILIES, family
from .._model import (
    INK,
    Band,
    Border,
    Cell,
    Image,
    Line,
    Look,
    Page,
    Piece,
    Row,
    Strip,
    Table,
    Text,
)
from . import (
    OWN,
    above,
    beyond,
    entries,
    field_code,
    fields,
    least,
    reports,
    tail,
    turned,
    under,
)
from .word_pages import parts as pages_of

_CLASS = {"sans": "fswiss\\fprq2", "serif": "froman\\fprq2", "mono": "fmodern\\fprq1"}
_ALIGN = {"left": "\\ql", "center": "\\qc", "right": "\\qr"}
_VALIGN = {"top": "\\clvertalt", "middle": "\\clvertalc", "bottom": "\\clvertalb"}
_BORDER = {
    "solid": "\\brdrs",
    "dashed": "\\brdrdash",
    "dotted": "\\brdrdot",
    "double": "\\brdrdb",
    "dashdot": "\\brdrdashd",
}

_TURN = {90: "\\cltxbtlr", 270: "\\cltxtbrl"}
_OFF = {"bold": "\\b0", "italic": "\\i0", "strike": "\\strike0"}
_OFF |= {"underline": "\\ulnone"}
_SIDES = ("top", "bottom", "left", "right")
_THIN = "\\pard\\plain\\sl-1\\slmult0\\fs2"
"""A paragraph without height: on a full page, 1 pt starts an empty one."""


def render(tables: Sequence[Table]) -> bytes:
    return _Writer(tables).document().encode("ascii")


class _Writer:
    def __init__(self, tables: Sequence[Table]) -> None:
        self.tables = tables
        every = [one for table in tables for one in table.every]
        looks = [look for table in every for look in _looks(table)]
        self.colors = list(dict.fromkeys(c for k in looks for c in _colors(k)))
        fonts = [tables[0].page.font, "Courier New"]
        fonts += [table.page.font for table in every]
        fonts += [look.font for look in looks if look.font]
        extra = [f for f in dict.fromkeys(fonts) if f not in fonts[:2]]
        self.fonts = [*fonts[:2], *extra]
        # A section without a header or footer would take the one before it.
        self.heads = any(table.page_header for table in tables)
        self.feet = any(table.notes or table.page_footer for table in tables)
        self.sizes = [len(some) for some in reports(tables)]
        self.number = 0
        """Which report of the file the table belongs to."""
        self.entries = entries(tables)
        self.mark = self.mark_first = ""
        """For a list of tables. It stands in front of the next text."""
        self.use(tables[0])

    def use(self, table: Table) -> None:
        self.table = table
        page = table.page
        self.font = ""
        if page.font != self.fonts[0]:
            self.font = f"\\f{self.fonts.index(page.font)}"
        self.size = f"{self.font}\\fs{round(page.font_size * 2)}"
        # A line of the whole table stands at the end of each page in Word.
        closing = table.closing
        self.closing = f"\\trbrdrb{self.border(closing)}" if closing else ""
        # What a cell without a line says. "\\brdrnone" would hide that line.
        self.none = "\\brdrtbl" if closing else "\\brdrnone"

    def start(self, height: int = 0, room: tuple[int, int] | None = None) -> str:
        """What every row says first. ``height`` is the least, in twips.

        Less than 0 is an exact height. Without one, a row is as high as its text.
        ``room`` is for a row that is wider than the table.
        """
        high = f"\\trrh{height}" if height else ""
        place = f"l\\trleft{room[0]}" if room else self.table.place[0]
        return (
            f"\\trgaph108\\trq{place}{high}"
            "\\trpaddt0\\trpaddft3\\trpaddb0\\trpaddfb3\\trkeep"
        )

    def document(self) -> str:
        out = ["{\\rtf1\\ansi\\ansicpg1252\\deff0\\uc1", "{\\fonttbl"]
        for i, font in enumerate(self.fonts):
            kind = family(font)
            names = FAMILIES[kind]
            out.append(
                f"{{\\f{i}\\{_CLASS[kind]} {names[0]}{{\\*\\falt {names[1]}}};}}"
            )
        out.append("}")
        if self.colors:
            out.append("{\\colortbl;" + "".join(map(_rgb, self.colors)) + "}")
        # Word would squeeze the spaces of a line to take one word more.
        out.append(f"\\jexpand{self.size}")
        for some in reports(self.tables):
            self.number += 1
            own = bool(fields(some[0]) & {*OWN})
            self.mark_first = _bookmark(f"table_{self.number}") if own else ""
            for table in some:
                self.use(table)
                if table is not self.tables[0]:
                    out.append("\\sect")
                last = own and len(some) > 1 and table is some[-1]
                out += self.one(_bookmark(f"table_{self.number}_end") if last else "")
        return "\n".join([*out, "}"]) + "\n"

    def one(self, end: str) -> list[str]:
        """One table in a section of its own. ``end`` is the mark behind it."""
        table = self.table
        out = [self.section(table.page)]
        pages = pages_of(table, self.heads, self.feet)
        # Else Word ends a header or footer with an empty line as high as a row.
        low = [f"{_THIN}\\par"] * (len(pages) > 1)
        nothing = [f"\\pard\\plain{self.size}\\par"]
        if self.heads:
            out.append("{\\header")
            for band in table.page_header:
                out += self.band(band, "bottom")
            out += [*(low if table.page_header else nothing), "}"]
        if self.feet:
            out.append("{\\footer")
            if table.notes:
                gap = f"\\pard\\plain{self.size}\\par"
                out += [gap] * table.gaps.notes_above
                out += self.rule(table.notes[0].look.border_top)
                out += [self.note(note) for note in table.notes]
                out += self.rule(table.notes[-1].look.border_bottom)
            for band in table.page_footer:
                out += self.band(band, "top")
            out += [*(low if table.notes or table.page_footer else nothing), "}"]
        if entry := self.entries.get(id(table)):
            self.entries[id(pages[0])] = entry
        for i, page in enumerate(pages):
            # Between two tables, on top of the page of the second one.
            out += [f"{_THIN}\\pagebb\\par"] * (i > 0)
            self.use(page)
            out += self.rows()
        self.use(table)
        return [*out, f"{_THIN}{end}\\par"]

    def rows(self) -> list[str]:
        """The titles, the header and the body, or the parts of a page."""
        table, out = self.table, []
        self.mark, self.mark_first = self.mark + self.mark_first, ""
        # A page is gone after this, and a later one can get its ``id``.
        if entry := self.entries.pop(id(table), None):
            kind, words = ord(entry[0]), _escape(entry[1])
            self.mark += f"{{\\tc\\tcf{kind}\\tcl1{{\\v {words}}}}}"
        for line in above(table, table.panel > 0):
            if isinstance(line, Row):
                out += self.cells(line, header=True)
            else:
                out += self.title(line)
        for row in table.header:
            if row.kind != "section":
                out += self.cells(row, header=True)
        end = len(table.body) - table.foot
        for row in table.body[:end]:
            out += self.cells(row, header=False)
        self.none = "\\brdrnone"  # No second line below the notes.
        for row in table.body[end:]:
            out += self.cells(row, header=False)
        for strip in table.strips:
            if out:
                empty = [f"\\pard\\plain{self.size}\\par"] * strip.gap
                out += empty or [f"{_THIN}\\par"]
            parts = []
            for one in strip.tables:
                self.use(one)
                parts.append(self.rows())
            self.use(table)
            out += parts[0] if len(parts) == 1 else self.beside(strip, parts)
        return out

    def beside(self, strip: Strip, parts: Sequence[Sequence[str]]) -> list[str]:
        """One row with a part in every second cell, each a table of its own."""
        start = strip.tables[0].page.margins[3] - self.table.page.margins[3]
        edges = [round(at * 1440) for at in accumulate(strip.columns, initial=start)]
        row = [f"\\trowd\\trgaph0\\trleft{edges[0]}"]
        row += [f"\\clvertalt\\cellx{edge}" for edge in edges[1:]]
        out = [*row]
        for i, part in enumerate(parts):
            if i:
                out.append("\\pard\\plain\\intbl\\cell")
            out += [*_nested(part), f"{_THIN}\\intbl\\cell"]
        # Word wants to know the row once more after the tables inside it.
        return [*out, *row, "\\row"]

    def section(self, page: Page) -> str:
        width, height = page.twips
        top, right, bottom, left = page.margin_twips
        turned = "\\lndscpsxn" if page.orientation == "landscape" else ""
        head = ""
        if count := len(self.table.page_header):
            head = f"\\headery{max(360, top - round(page.font_size * 28) * count)}"
        foot = ""
        if self.table.notes or self.table.page_footer:
            foot = f"\\footery{bottom}"
        return (
            f"\\sectd\\sbkpage{turned}\\pgwsxn{width}\\pghsxn{height}"
            f"\\margt{top}\\margb{bottom}\\margl{left}\\margr{right}{head}{foot}"
        )

    # ---- lines of text ------------------------------------------------------

    def band(self, band: Band, side: str) -> list[str]:
        """A line at the edge of the paper: a table with a cell for each side."""
        page = self.table.page
        _, right, _, left = page.margin_twips
        width = page.twips[0] - left - right
        look = band.look
        line = self.border(getattr(look, f"border_{side}"))
        others = [s[0] for s in _SIDES if s != side]
        borders = "".join(f"\\clbrdr{s}\\brdrnone" for s in others)
        borders += f"\\clbrdr{side[0]}{line}{self.shade(look)}"
        slots = band.slots
        out = ["\\trowd\\trgaph0\\trleft0"]
        for i in range(1, len(slots) + 1):
            edge = width if i == len(slots) else width // len(slots) * i
            out.append(f"{borders}\\cellx{edge}")
        for align, text in slots:
            props = "".join(self.tokens(look))
            out.append(
                f"\\pard\\plain\\intbl{self.size} {_ALIGN[align]}{props} "
                f"{self.text(text)}\\cell"
            )
        return [*out, "\\row"]

    def title(self, line: Line) -> list[str]:
        look = line.look
        borders = "".join(
            f"\\clbrdr{side[0]}{self.border(border)}"
            for side in _SIDES[:2]
            if (border := getattr(look, f"border_{side}"))
        )
        text = ""
        if line.text:
            props, inner = self.wrapped(line.text, look)
            text = f"{_ALIGN[look.align or 'left']}{props} {inner}"
        kind = f"\\trhdr{self.closing}"
        room = beyond(self.table, line)
        return self.merged(f"{borders}{self.shade(look)}", text, kind, room)

    def merged(
        self,
        cell: str,
        text: str,
        kind: str = "",
        room: tuple[int, int] | None = None,
    ) -> list[str]:
        """A row with one cell as wide as the table, or in its own ``room``."""
        edges = room[1:] if room else self.table.edges
        out = [f"\\trowd{kind}{self.start(room=room)}"]
        merges = ["" if room else "\\clmgf", *["\\clmrg"] * (len(edges) - 1)]
        out += [f"{cell}{m}\\cellx{e}" for m, e in zip(merges, edges, strict=True)]
        out.append(f"\\pard\\plain\\intbl{self.size}{text}\\cell")
        out += ["\\pard\\plain\\intbl\\cell"] * (len(edges) - 1)
        return [*out, "\\row"]

    def rule(self, border: Border | None) -> list[str]:
        """A line beside the notes, as wide as the table and not as the page."""
        if border is None:
            return []
        start = "\\pard\\plain\\intbl"
        return [  # 3 pt to the letters, as in a PDF.
            line.replace(start, f"{start}\\sl-60\\slmult0")
            for line in self.merged(f"\\clbrdrt{self.border(border)}", "")
        ]

    def note(self, line: Line) -> str:
        look = line.look
        align = _ALIGN[look.align or "left"]
        size = f"{self.font}\\fs{round((look.size or self.table.page.font_size) * 2)}"
        props = "".join(self.tokens(replace(look, size=None)))
        fill = self.shade(look, "\\cbpat")
        text = self.text(line.text)
        aside = f"\\li{at}" if (at := self.table.notes_start) else ""
        return f"\\pard\\plain{align}{aside}{fill}{size}{props} {text}\\par"

    # ---- rows ---------------------------------------------------------------

    def cells(self, row: Row, header: bool) -> list[str]:
        start = ("\\trowd\\trhdr" if header else "\\trowd") + self.closing
        height = least(row)
        room = beyond(self.table, row) if row.kind == "section" else None
        start += self.start(-height if row.kind == "figure" else height, room)
        out = [start.removesuffix("\\trkeep") if row.divided else start]
        texts = []
        edges = iter(room[1:] if room else self.table.edges)
        if room:
            row = replace(row, cells=(replace(row.cells[0], columns=1),))
        keep = "\\keepn" if row.keep else ""
        for cell in row.cells:
            line, gap, cell = under(row, cell)
            cell = replace(cell, look=turned(cell.look))
            spanner = row.kind == "spanner"
            down = "" if cell.rows == 1 else "\\clvmgf" if cell.rows else "\\clvmrg"
            for i in range(cell.columns):
                merge = "" if cell.columns == 1 else "\\clmrg" if i else "\\clmgf"
                look = cell.look
                if i:
                    look = replace(look, border_left=None)
                if i < cell.columns - 1:
                    look = replace(look, border_right=None)
                borders, pads, valign = self.cell(look)
                valign = down + valign + _TURN.get(look.rotate or 0, "")
                parts = (
                    (valign, borders, pads, merge)
                    if spanner
                    else (borders, merge, pads, valign)
                )
                out.append(f"{''.join(parts)}\\cellx{next(edges)}")
            align = _ALIGN[cell.look.align or "left"]
            indent = round(cell.indent * self.table.indent * 20)
            low = 0 if spanner and not cell.text else tail(cell.look)
            left = f"\\sa{low}" if low else ""
            left += f"\\li{indent}" if indent else ""
            left += f"\\brdrb{self.border(line, gap)}" if line else ""
            if header or spanner or cell.columns > 1:
                props, text = self.wrapped(cell.text, cell.look)
            else:
                props, text = "", self.props(cell.look) + self.text(cell.text)
            if cell.columns > 1 or spanner:
                text = f"{props} {text}" if text or spanner else ""
                texts.append(
                    f"\\pard\\plain\\intbl{self.size}{keep}{left}{align}{text}\\cell"
                )
                texts += ["\\pard\\plain\\intbl\\cell"] * (cell.columns - 1)
                continue
            texts.append(
                f"\\pard\\plain\\intbl {self.size}{keep}{left}{align}{props} "
                f"{text}\\cell"
            )
        return [*out, *texts, "\\row"]

    def cell(self, look: Look) -> tuple[str, str, str]:
        borders = "".join(
            f"\\clbrdr{side[0]}{self.border(line) if line else self.none}"
            for side in _SIDES
            for line in (getattr(look, f"border_{side}"),)
        )
        rest = self.shade(look)
        # Word reads the top padding under the name of the left one, and back.
        for name, letter in (
            ("top", "l"),
            ("right", "r"),
            ("bottom", "b"),
            ("left", "t"),
        ):
            pad = getattr(look, f"pad_{name}")
            if pad is not None:
                size = round(pad * 20) - (tail(look) if name == "bottom" else 0)
                rest += f"\\clpad{letter}{size}\\clpadf{letter}3"
        return borders, rest, _VALIGN[look.valign] if look.valign else ""

    def shade(self, look: Look, word: str = "\\clcbpat") -> str:
        return f"{word}{self.color(look.background)}" if look.background else ""

    def border(self, border: Border | None, gap: int = 0) -> str:
        if border is None:
            return "\\brdrnone"
        color = "" if border.color == INK else f"\\brdrcf{self.color(border.color)}"
        width = max(1, round(border.width * 20))
        space = f"\\brsp{gap}" if gap else ""
        return f"{_BORDER[border.style]}\\brdrw{width}{space}{color}"

    # ---- text ---------------------------------------------------------------

    def color(self, color: str) -> int:
        return self.colors.index(color) + 1

    def props(self, look: Look) -> str:
        return "".join(f"{token} " for token in self.tokens(look))

    def tokens(self, look: Look) -> list[str]:
        tokens = [
            word
            for word, on in (
                ("\\b", look.bold),
                ("\\i", look.italic),
                ("\\ul", look.underline),
                ("\\strike", look.strike),
            )
            if on
        ]
        if look.size:
            tokens.append(f"\\fs{round(look.size * 2)}")
        if look.color:
            tokens.append(f"\\cf{self.color(look.color)}")
        if look.font and look.font != self.table.page.font:
            tokens.append(f"\\f{self.fonts.index(look.font)}")
        return tokens

    def wrapped(self, text: Text, look: Look) -> tuple[str, str]:
        """What the paragraph says, and the text. Only the text is bold."""
        inner = self.text(text)
        if look.bold and inner:
            inner = f"{{\\b {inner}}}"
        return "".join(self.tokens(replace(look, bold=None))), inner

    def text(self, text: Text) -> str:
        out, self.mark = [self.mark], ""
        for i, piece in enumerate(text):
            first = i == 0 or text[i - 1].text.endswith("\n")
            last = i == len(text) - 1 or text[i + 1].text.startswith("\n")
            out.append(self.piece(piece, first, last))
        return "".join(out)

    def piece(self, piece: Piece, first: bool, last: bool) -> str:
        text = "\\line ".join(
            _spaces(line, first or i > 0, last or i < count)
            for lines in [_escape(piece.text).split("\n")]
            for count in [len(lines) - 1]
            for i, line in enumerate(lines)
        )
        if piece.field:
            mark = f"table_{self.number}"
            code = field_code(piece.field, mark, self.sizes[self.number - 1] == 1)
            code = re.sub(r"\{(.*?)\}", lambda x: _field(x[1]), code)
            text = _field(code)
        if piece.image:
            return _picture(piece.image)
        if piece.look is not None:
            off = (w for name, w in _OFF.items() if getattr(piece.look, name) is False)
            props = "".join(f"{word} " for word in off) + self.props(piece.look)
            if piece.look.background:
                fill = self.color(piece.look.background)
                props = f"\\chshdng0\\chcbpat{fill} {props}"
            text = f"{{{props}{text}}}" if props else text
        if piece.script:
            text = f"{{\\{piece.script} {text}\\nosupersub}}"
        if piece.link:
            link = _escape(piece.link.replace('"', "%22"))
            text = f'{{\\field{{\\*\\fldinst HYPERLINK "{link}"}}{{\\fldrslt {text}}}}}'
        return text


def _field(code: str) -> str:
    return f"{{\\field{{\\*\\fldinst {code}}}}}"


def _bookmark(name: str) -> str:
    return f"{{\\*\\bkmkstart {name}}}{{\\*\\bkmkend {name}}}"


def _nested(lines: Sequence[str]) -> list[str]:
    """The rows of a table as those of a table in a cell.

    There, what a row says about itself stands after its text.
    """
    out: list[str] = []
    row: list[str] = []
    for line in lines:
        if line.startswith("\\pard"):
            text = line.replace("\\intbl", "\\intbl\\itap2", 1).removesuffix("\\cell")
            out.append(f"{text}\\nestcell{{\\nonesttables\\par}}")
        elif line == "\\row":
            inner = "\n".join(row)
            out.append(
                f"{{\\*\\nesttableprops\n{inner}\n\\nestrow}}{{\\nonesttables\\par}}"
            )
            row = []
        else:
            row.append(line)
    return out


def _looks(table: Table) -> Iterable[Look]:
    """Every look, column by column, which is the order of R's colour table."""
    rows = (*table.body, *table.header)
    for column in range(len(table.widths)):
        for row in rows:
            if column < len(row.cells):
                yield from _of(row.cells[column])
    for line in (*table.titles, *table.notes):
        yield from _of(line)
    for band in (*table.page_header, *table.page_footer):
        yield band.look
        for _, text in band.slots:
            yield from (p.look for p in text if p.look is not None)


def _of(thing: Cell | Line) -> Iterable[Look]:
    yield thing.look
    yield from (p.look for p in thing.text if p.look is not None)


def _colors(look: Look) -> Iterable[str]:
    borders = (getattr(look, f"border_{side}") for side in _SIDES)
    colors = (b.color for b in borders if b is not None and b.color != INK)
    return (c for c in (look.color, look.background, *colors) if c)


def _picture(image: Image) -> str:
    size = f"\\picwgoal{round(image.width * 20)}\\pichgoal{round(image.height * 20)}"
    # In short lines, because some programs cannot read a very long one.
    data = "\n".join(wrap(image.data.hex(), 128))
    return f"{{\\pict\\{image.kind}blip{size}\n{data}}}"


def _rgb(color: str) -> str:
    red, green, blue = bytes.fromhex(color[1:])
    return f"\\red{red}\\green{green}\\blue{blue};"


def _escape(text: str) -> str:
    text = re.sub(r"([\\{}])", r"\\\1", text)
    if text.isascii():
        return text
    return re.sub(r"[^\x00-\x7f]", _unicode, text)


def _unicode(found: re.Match[str]) -> str:
    raw = found[0].encode("utf-16-le")
    units = (
        int.from_bytes(raw[i : i + 2], "little", signed=True)
        for i in range(0, len(raw), 2)
    )
    return "".join(f"\\u{unit}?" for unit in units)


def _spaces(line: str, first: bool, last: bool) -> str:
    """Spaces that Word would drop or join become spaces that stay."""
    if "  " not in line and line[:1] != " " and line[-1:] != " ":
        return line

    def swap(found: re.Match[str]) -> str:
        count = len(found[0])
        edge = (first and found.start() == 0) or (last and found.end() == len(line))
        return "\\~" * count if edge else "\\~" * (count - 1) + " "

    return re.sub(" +", swap, line)
