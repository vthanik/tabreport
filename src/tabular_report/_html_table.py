"""An HTML table, with its styles written into it, as cells with their looks."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace

from ._css import RANK, Css, Line, Lose, Style, length, look, parse, with_tag
from ._html import Node, read
from ._model import Align, Image, Script
from ._picture import image_size, inside, sized

Draw = Callable[[str, Css, Style], "Image | None"]
"""Makes a picture of an SVG drawing, with its size, in text of this style."""

_BLOCKS = {"p", "div", "ul", "ol", "li", "blockquote", "pre", "table", "tr"}
_BLOCKS |= {f"h{i}" for i in range(1, 7)}
_SILENT = {"script", "style", "title", "template"}
_PARTS = {"input", "button", "select", "textarea", "video", "audio", "iframe"}
_PARTS |= {"canvas", "object"}
_SPACE = re.compile(r"[ \t\r\n\f]+")
_LEVEL = 5
"""Spaces a browser pushes a list to the right."""


@dataclass(slots=True)
class Run:
    """Text with one style, or a picture."""

    text: str
    style: Style
    script: Script | None = None
    link: str | None = None
    image: Image | None = None
    mark: bool = False
    """The mark of a note, which is no part of the value."""


@dataclass(slots=True)
class HtmlCell:
    row: int
    column: int
    rows: int
    columns: int
    style: Style
    runs: list[Run]
    pads: tuple[float, ...]
    lines: list[Line | None] = field(default_factory=list)
    """Top, right, bottom and left, after its neighbours had their say."""
    stub: bool = False


@dataclass(slots=True)
class HtmlRow:
    classes: set[str]
    part: str
    height: float
    cells: list[HtmlCell]
    inset: bool = False
    """The line below a heading does not reach the edges of its cell."""
    grand: bool = False
    """A summary of all rows, which is in no group."""


@dataclass(slots=True)
class HtmlTable:
    style: Style
    rows: list[HtmlRow]
    count: int
    """How many columns."""
    columns: list[str]
    """The CSS width of each column, or ``""``."""
    width: str
    place: Align


def read_table(table: Node, lose: Lose, draw: Draw) -> HtmlTable:
    css = parse(table.get("style"))
    root = look(with_tag("table", css), Style(), lose)
    known: dict[tuple[int, str, str], Style] = {}

    def styled(node: Node, parent: Style) -> Style:
        key = (id(parent), node.tag, node.get("style"))
        if key not in known:
            known[key] = look(with_tag(node.tag, parse(key[2])), parent, lose)
        return known[key]

    rows: list[HtmlRow] = []
    boxes: list[tuple[int, int, Style]] = []
    owners: list[Style] = []
    for part in _parts(table):
        section = root if part is table else styled(part, root)
        start = len(rows)
        lines = [line for line in part.elements("tr") if not _gone(line)]
        if _gone(part):
            continue
        held: dict[int, int] = {}
        for i, line in enumerate(lines):
            style = styled(line, section)
            owners.append(style)
            tag = "tbody" if part is table else part.tag
            row = HtmlRow(line.classes, tag, style.height, [])
            rows.append(row)
            at = 0
            for node in line.elements("td", "th"):
                while held.get(at, 0) > i:
                    at += 1
                down = min(_span(node, "rowspan"), len(lines) - i)
                wide = _span(node, "colspan")
                held.update(dict.fromkeys(range(at, at + wide), i + down))
                own = styled(node, style)
                if _gone(node):
                    continue
                inner, pads = _box(node, own, lose)
                row.grand |= "gt_grand_summary_row" in node.classes
                row.inset |= inner is not None and at + wide > at
                cell = HtmlCell(
                    start + i,
                    at,
                    down,
                    wide,
                    own,
                    _Writer(own, lose, draw).read(node),
                    pads,
                    list(inner) if inner else [],
                    "gt_stub" in node.classes or "gt_stub_row_group" in node.classes,
                )
                row.cells.append(cell)
                row.height = max(row.height, own.height)
                at += wide
        if len(rows) > start and part is not table:
            boxes.append((start, len(rows), section))
    count = max((c.column + c.columns for r in rows for c in r.cells), default=0)
    _collapse(rows, count, owners, boxes, root)
    cols = [c for g in (table, *table.elements("colgroup")) for c in g.elements("col")]
    widths = [parse(col.get("style")).get("width", "") for col in cols]
    return HtmlTable(
        root,
        rows,
        count,
        (widths + [""] * count)[:count],
        css.get("width", "auto"),
        _place(css),
    )


def _place(css: dict[str, str]) -> Align:
    left, right = (css.get(f"margin-{side}", "auto") for side in ("left", "right"))
    if left != "auto":
        return "left"
    return "center" if right == "auto" else "right"


def _parts(table: Node) -> list[Node]:
    """The parts in the order a browser prints them."""
    out = [*table.elements("thead"), *table.elements("tbody")]
    if table.elements("tr"):
        out.append(table)
    return [*out, *table.elements("tfoot")]


def _gone(node: Node) -> bool:
    return parse(node.get("style")).get("display") == "none"


def _span(node: Node, name: str) -> int:
    text = node.get(name).strip()
    return max(1, int(text)) if text.isdecimal() else 1


def _box(
    node: Node, own: Style, lose: Lose
) -> tuple[tuple[Line | None, ...] | None, tuple[float, ...]]:
    """The lines and paddings of a box that fills the cell.

    ``great_tables`` draws the line below a spanner on such a box.
    """
    inside = node.elements()
    alone = len(inside) == 1 and not any(
        isinstance(c, str) and c.strip() for c in node.children
    )
    css = parse(inside[0].get("style")) if alone else {}
    if not css or not (inside[0].tag in _BLOCKS or "display" in css):
        return None, own.pads
    box = look(css, own, lambda _: None)
    pads = tuple(a + b for a, b in zip(own.pads, box.pads, strict=True))
    seen = any(line and line.style != "hidden" for line in box.borders)
    return (box.borders if seen else None), pads


# ---- lines ------------------------------------------------------------------


_Edge = tuple[str, int, int]
"""Which way a line runs, and where: its row and its column."""


def _collapse(
    rows: Sequence[HtmlRow],
    count: int,
    owners: Sequence[Style],
    boxes: Sequence[tuple[int, int, Style]],
    root: Style,
) -> None:
    """Let neighbours agree on one line between them (CSS 2.1, 17.6.2.1).

    ``hidden`` wins, then the wider line, then the style, then the cell over its
    row, section and table, then the cell further up or to the left.
    """
    best: dict[_Edge, tuple[tuple[float, ...], Line]] = {}

    def offer(line: Line | None, level: int, edges: list[_Edge]) -> None:
        if line is None:
            return
        rank = (line.style == "hidden", line.width, RANK[line.style], level)
        for edge in edges:
            if edge not in best or rank > best[edge][0]:
                best[edge] = (rank, line)

    def around(
        lines: Sequence[Line | None], level: int, top: int, low: int, at: int, end: int
    ) -> None:
        offer(lines[2], level, [("across", low, c) for c in range(at, end)])
        offer(lines[0], level, [("across", top, c) for c in range(at, end)])
        offer(lines[1], level, [("down", r, end) for r in range(top, low)])
        offer(lines[3], level, [("down", r, at) for r in range(top, low)])

    # Below and right first: of two equal lines the upper or left cell wins.
    cells = [cell for row in rows for cell in row.cells]
    for cell in cells:
        end = cell.column + cell.columns
        low = cell.row + cell.rows
        around(cell.style.borders, 4, cell.row, low, cell.column, end)
    for i, style in enumerate(owners):
        around(style.borders, 3, i, i + 1, 0, count)
    for start, stop, style in boxes:
        around(style.borders, 2, start, stop, 0, count)
    around(root.borders, 1, 0, len(rows), 0, count)

    def seen(edge: _Edge) -> Line | None:
        line = best[edge][1] if edge in best else None
        return None if line is None or line.style == "hidden" else line

    for cell in cells:
        end, low = cell.column + cell.columns, cell.row + cell.rows
        four = [
            seen(("across", cell.row, cell.column)),
            seen(("down", cell.row, end)),
            seen(("across", low, cell.column)),
            seen(("down", cell.row, cell.column)),
        ]
        own = cell.lines or [None] * 4
        cell.lines = [a or b for a, b in zip(own, four, strict=True)]


# ---- text -------------------------------------------------------------------


class _Writer:
    """Reads what is inside a cell, with white space as a browser prints it."""

    def __init__(self, base: Style, lose: Lose, draw: Draw) -> None:
        self.base = base
        self.lose = lose
        self.draw = draw
        self.out: list[Run] = []
        self.at_start = True
        self.new_line = False
        """A line is due, but only if more text comes."""
        self.in_mark = False

    def read(self, node: Node) -> list[Run]:
        self.walk(node, self.base, None, None)
        self.trim(" \n")
        for run in self.out:
            if self.base.wrap and not run.style.wrap:
                run.text = run.text.replace(" ", "\u00a0")
        shown = any(run.image or not run.style.hidden for run in self.out)
        return self.out if shown else []

    def walk(
        self, node: Node, at: Style, script: Script | None, link: str | None
    ) -> None:
        row = _in_row(parse(node.get("style")))
        for i, child in enumerate(node.children):
            if isinstance(child, str):
                self.text(child, at, script, link)
                continue
            tag = child.tag
            css = parse(child.get("style"))
            if tag in _SILENT or css.get("display") == "none":
                continue
            if tag == "br":
                if not at.pre:
                    self.trim()
                self.text("\n", replace(at, pre=True), None, None)
            elif tag == "svg":
                size = {name: child.get(name) for name in ("width", "height")}
                around = look(_only(css, "color", "font"), at, self.lose)
                self.picture(self.draw(child.get("svg"), size | dict(css), around))
            elif tag == "img":
                self.picture(self.image(child, css, at))
            elif tag in _PARTS:
                self.lose(f"a part of a web page, <{tag}>")
            else:
                if row and i:
                    self.text(" ", at, None, None)
                self.element(child, css, at, script, link, row)

    def element(
        self,
        node: Node,
        css: Css,
        at: Style,
        script: Script | None,
        link: str | None,
        beside: bool,
    ) -> None:
        tag = node.tag
        if tag == "a":
            link = self.target(node.get("href"))
            tag = "a" if node.get("href") else "span"
        inside = look(with_tag(tag, css), at, self.lose)
        script = {"sup": "super", "sub": "sub"}.get(tag, script)  # type: ignore[assignment]
        script = _raised(css.get("vertical-align", "")) or script
        display = css.get("display", "")
        box = beside or display.startswith("inline-")
        block = not box and (
            tag in _BLOCKS if not display else display not in ("inline", "contents")
        )
        if pair := _stacked(node, css):
            self.text(pair[0], at, "super", link)
            self.text(pair[1], at, "sub", link)
            return
        if block:
            self.edge()
        elif box:
            # A coloured box, such as a button, keeps the space beside its text.
            space = ""
            if inside.under != at.under:
                wide = (inside.pads[1] + inside.pads[3]) / 2
                space = "\u00a0" * round(wide / (0.278 * inside.size))
            before, was, self.at_start = len(self.out), self.at_start, True
            self.text(space, inside, None, None)
        if tag == "li":
            self.bullet(node, inside)
        around = self.in_mark
        self.in_mark = around or "gt_footnote_marks" in node.classes
        self.walk(node, inside, script, link)
        self.in_mark = around
        if block:
            self.edge()
        elif box:
            self.trim()
            self.text(space, inside, None, None)
            self.at_start = was and len(self.out) == before

    def bullet(self, node: Node, style: Style) -> None:
        parent, level = node.parent, 0
        mark = "\u2022"
        if parent is not None and parent.tag == "ol":
            mark = f"{parent.elements('li').index(node) + 1}."
        while parent is not None:
            level += parent.tag in ("ul", "ol")
            parent = parent.parent
        text = "\u00a0" * _LEVEL * level + mark + " "
        self.text(text, replace(style, pre=True), None, None)

    def text(
        self, text: str, style: Style, script: Script | None, link: str | None
    ) -> None:
        if not style.pre:
            text = _SPACE.sub(" ", text)
            if self.at_start:
                text = text.lstrip(" ")
        if not text:
            return
        if self.new_line:
            self.out.append(Run("\n", self.base))
            self.new_line = False
        self.at_start = text[-1] == "\n" or (text[-1] == " " and not style.pre)
        if style.hidden:
            # Room for text that is not to be seen.
            text = re.sub(r"\S", "\u2007", text)
        if style.transform != "none":
            text = _cased(text, style.transform)
        parts = re.findall(r"[^a-zß-öø-ÿ]+|[a-zß-öø-ÿ]+", text)
        if not style.small_caps:
            parts = [text]
        for part in parts:
            own = style
            if style.small_caps and part != part.upper():
                part, own = part.upper(), replace(style, size=style.size * 0.8)
            self.out.append(Run(part, own, script, link, mark=self.in_mark))

    def edge(self) -> None:
        """The edge of a block: a new line, but only between two texts."""
        self.trim()
        self.new_line = self.new_line or (
            bool(self.out) and self.out[-1].text[-1:] != "\n"
        )
        self.at_start = True

    def trim(self, also: str = "") -> None:
        """White space at the end of a line does not print."""
        while self.out and (run := self.out[-1]).image is None:
            run.text = run.text.rstrip(also if run.style.pre else also + " ")
            if run.text:
                break
            self.out.pop()

    def picture(self, image: Image | None) -> None:
        if image is not None:
            if self.new_line:
                self.out.append(Run("\n", self.base))
                self.new_line = False
            self.out.append(Run("", self.base, image=image))
            self.at_start = False

    def target(self, href: str) -> str | None:
        """Web and mail addresses. Anything else is only text."""
        if not href or re.match(r"(https?://|mailto:)", href, re.I):
            return href or None
        self.lose(f"the target of the link '{href[:60]}'")
        return None

    def image(self, node: Node, css: Css, style: Style) -> Image | None:
        """A picture that is inside the page. Nothing is loaded from elsewhere."""
        source = node.get("src")
        said = {name: node.get(name) for name in ("width", "height")} | dict(css)
        found = re.match(r"data:image/(svg\+xml|png|jpe?g)(;[^,]*)?,", source)
        if not found:
            what = source.split(",")[0] if source[:5] == "data:" else source
            self.lose(f"the picture '{what[:60]}', which is not inside the table")
            return None
        data = inside(found[2] or "", source[found.end() :])
        if found[1] == "svg+xml":
            tree = read(data.decode("utf-8", "replace"))
            svg = next((n for n in tree.walk() if n.tag == "svg"), tree)
            if not said.get("width") and not said.get("height"):
                said = {name: svg.get(name) for name in ("width", "height")}
                said |= parse(svg.get("style"))
            return self.draw(svg.get("svg"), said, style)
        pixels = image_size(data)
        if pixels is None:
            self.lose("a picture that cannot be read")
            return None
        return Image(data, *sized(said, style.size, pixels), node.get("alt"))


def _only(css: Css, *starts: str) -> Css:
    return {name: value for name, value in css.items() if name.startswith(starts)}


def _in_row(css: Css) -> bool:
    flow = css.get("flex-direction", "") + css.get("flex-flow", "")
    return css.get("display") in ("flex", "inline-flex") and "column" not in flow


def _stacked(node: Node, css: Css) -> tuple[str, str] | None:
    """Two small numbers above each other, as the two of an isotope."""
    up, *rest = node.children or [""]
    if (
        css.get("display") == "inline-block"
        and _raised(css.get("vertical-align", "")) == "sub"
        and isinstance(up, str)
        and len(rest) == 2
        and isinstance(rest[0], Node)
        and rest[0].tag == "br"
        and isinstance(rest[1], str)
    ):
        return up.strip(), rest[1].strip()
    return None


def _raised(value: str) -> Script | None:
    amount = length(value) or 0.0
    if value in ("super", "text-top") or amount > 0:
        return "super"
    return "sub" if value in ("sub", "text-bottom") or amount < 0 else None


def _cased(text: str, how: str) -> str:
    if how == "capitalize":
        return re.sub(r"(^|[^\w'’])([^\W\d_])", lambda m: m[1] + m[2].upper(), text)
    return text.upper() if how == "uppercase" else text.lower()
