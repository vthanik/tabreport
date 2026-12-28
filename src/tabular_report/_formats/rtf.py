"""Write the finished table as RTF. Word breaks the pages."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

from .._measure import FAMILIES, family
from .._model import INK, Border, Cell, Line, Look, Page, Piece, Row, Table, Text
from . import above, row_height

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
_SIDES = ("top", "bottom", "left", "right")


def render(tables: Sequence[Table]) -> bytes:
    return _Writer(tables).document().encode("ascii")


class _Writer:
    def __init__(self, tables: Sequence[Table]) -> None:
        self.tables = tables
        self.table = tables[0]
        page = self.table.page
        looks = [look for table in tables for look in _looks(table)]
        self.colors = list(dict.fromkeys(c for k in looks for c in _colors(k)))
        fonts = [page.font, "Courier New", *(k.font for k in looks if k.font)]
        extra = [f for f in dict.fromkeys(fonts) if f not in fonts[:2]]
        self.fonts = [*fonts[:2], *extra]
        self.size = f"\\fs{round(page.font_size * 2)}"
        height = round(row_height(page.font_size) * 20)
        self.row = f"\\trgaph108\\trqc\\trrh{height}\\trpaddt0\\trpaddft3"
        self.row += "\\trpaddb0\\trpaddfb3"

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
        out.append(self.size)
        for i, table in enumerate(self.tables):
            self.table = table
            if i:
                out.append("\\sect")
            out += self.one()
        return "\n".join([*out, "}"]) + "\n"

    def one(self) -> list[str]:
        """One table in a section of its own."""
        table = self.table
        out = [self.section(table.page)]
        if table.notes:
            out.append("{\\footer")
            out += [self.note(note) for note in table.notes]
            out.append("}")
        for line in above(table, continued=True):
            if isinstance(line, Row):
                out += self.cells(line, header=True)
            else:
                out += self.title(line)
        for row in table.header:
            if row.kind != "section":
                out += self.cells(row, header=True)
        for row in table.body:
            out += self.cells(row, header=False)
        return [*out, f"\\pard\\plain{self.size}\\par"]

    def section(self, page: Page) -> str:
        width, height = page.twips
        top, right, bottom, left = page.margin_twips
        turned = "\\lndscpsxn" if page.orientation == "landscape" else ""
        foot = f"\\footery{bottom}" if self.table.notes else ""
        return (
            f"\\sectd\\sbkpage{turned}\\pgwsxn{width}\\pghsxn{height}"
            f"\\margt{top}\\margb{bottom}\\margl{left}\\margr{right}{foot}"
        )

    # ---- rows ---------------------------------------------------------------

    def title(self, line: Line) -> list[str]:
        edges = self.table.edges
        out = [f"\\trowd\\trhdr{self.row}"]
        merges = ["\\clmgf", *["\\clmrg"] * (len(edges) - 1)]
        out += [f"{m}\\cellx{e}" for m, e in zip(merges, edges, strict=True)]
        if line.text:
            text = self.wrapped(line.text, line.look)
            align = _ALIGN[line.look.align or "left"]
            out.append(f"\\pard\\plain\\intbl{self.size}{align} {text}\\cell")
        else:
            out.append(f"\\pard\\plain\\intbl{self.size}\\cell")
        out += ["\\pard\\plain\\intbl\\cell"] * (len(edges) - 1)
        return [*out, "\\row"]

    def note(self, line: Line) -> str:
        align = _ALIGN[line.look.align or "left"]
        text = self.wrapped(line.text, line.look)
        return f"\\pard\\plain{align}{self.size} {text}\\par"

    def cells(self, row: Row, header: bool) -> list[str]:
        start = "\\trowd\\trhdr" if header else "\\trowd"
        out = [start + self.row + ("\\trkeep" if row.keep else "")]
        texts = []
        edges = iter(self.table.edges)
        keep = "\\keepn" if row.keep else ""
        for cell in row.cells:
            look = self.cell(cell.look)
            spanner = row.kind == "spanner"
            down = "" if cell.rows == 1 else "\\clvmgf" if cell.rows else "\\clvmrg"
            for i in range(cell.columns):
                merge = "" if cell.columns == 1 else "\\clmrg" if i else "\\clmgf"
                borders, pads, valign = look
                valign = down + valign
                parts = (
                    (valign, borders, pads, merge)
                    if spanner
                    else (borders, merge, pads, valign)
                )
                out.append(f"{''.join(parts)}\\cellx{next(edges)}")
            align = _ALIGN[cell.look.align or "left"]
            if cell.columns > 1 or spanner:
                text = self.wrapped(cell.text, cell.look)
                text = f" {text}" if text or spanner else ""
                texts.append(
                    f"\\pard\\plain\\intbl{self.size}{keep}{align}{text}\\cell"
                )
                texts += ["\\pard\\plain\\intbl\\cell"] * (cell.columns - 1)
                continue
            indent = round(cell.indent * self.table.indent * 20)
            left = f"\\li{indent}" if indent else ""
            text = (
                self.wrapped(cell.text, cell.look)
                if header
                else self.props(cell.look) + self.text(cell.text)
            )
            texts.append(
                f"\\pard\\plain\\intbl {self.size}{keep}{left}{align} {text}\\cell"
            )
        return [*out, *texts, "\\row"]

    def cell(self, look: Look) -> tuple[str, str, str]:
        borders = "".join(
            f"\\clbrdr{side[0]}{self.border(getattr(look, f'border_{side}'))}"
            for side in _SIDES
        )
        rest = ""
        if look.background:
            rest += f"\\clcbpat{self.color(look.background)}"
        # Word reads the top padding under the name of the left one, and back.
        for name, letter in (
            ("top", "l"),
            ("left", "t"),
            ("bottom", "b"),
            ("right", "r"),
        ):
            pad = getattr(look, f"pad_{name}")
            if pad is not None:
                rest += f"\\clpad{letter}{round(pad * 20)}\\clpadf{letter}3"
        return borders, rest, _VALIGN[look.valign] if look.valign else ""

    def border(self, border: Border | None) -> str:
        if border is None:
            return "\\brdrnone"
        color = "" if border.color == INK else f"\\brdrcf{self.color(border.color)}"
        width = max(1, round(border.width * 20))
        return f"{_BORDER[border.style]}\\brdrw{width}{color}"

    # ---- text ---------------------------------------------------------------

    def color(self, color: str) -> int:
        return self.colors.index(color) + 1

    def props(self, look: Look) -> str:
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
        if look.font and look.font != self.fonts[0]:
            tokens.append(f"\\f{self.fonts.index(look.font)}")
        return "".join(f"{t} " for t in tokens)

    def wrapped(self, text: Text, look: Look) -> str:
        props = self.props(look)
        inner = self.text(text)
        return f"{{{props}{inner}}}" if props and inner else inner

    def text(self, text: Text) -> str:
        out = []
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
        if piece.look is not None and (props := self.props(piece.look)):
            text = f"{{{props}{text}}}"
        if piece.script:
            text = f"{{\\{piece.script} {text}\\nosupersub}}"
        if piece.link:
            link = _escape(piece.link.replace('"', "%22"))
            text = f'{{\\field{{\\*\\fldinst HYPERLINK "{link}"}}{{\\fldrslt {text}}}}}'
        return text


def _looks(table: Table) -> Iterable[Look]:
    """Every look, column by column, which is the order of R's colour table."""
    rows = (*table.body, *table.header)
    for column in range(len(table.widths)):
        for row in rows:
            if column < len(row.cells):
                yield from _of(row.cells[column])
    for line in (*table.titles, *table.notes):
        yield from _of(line)


def _of(thing: Cell | Line) -> Iterable[Look]:
    yield thing.look
    yield from (p.look for p in thing.text if p.look is not None)


def _colors(look: Look) -> Iterable[str]:
    borders = (getattr(look, f"border_{side}") for side in _SIDES)
    colors = (b.color for b in borders if b is not None and b.color != INK)
    return (c for c in (look.color, look.background, *colors) if c)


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
