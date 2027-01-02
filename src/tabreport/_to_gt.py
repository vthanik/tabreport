"""Hand the printed table to ``great_tables``, to go on with it there."""

from __future__ import annotations

from collections.abc import Collection, Iterator, Sequence
from dataclasses import replace
from html import escape
from typing import TYPE_CHECKING, Any, NamedTuple

import narwhals as nw

from ._bands import program
from ._errors import InputError, warn
from ._formats.console import plain
from ._model import Cell, Line, Look, Piece, Row, Table, Text
from ._resolve import resolve
from ._settings import Settings, Spanner
from ._text import line

if TYPE_CHECKING:
    from great_tables import GT

    from ._ready import Ready

GROUP = "section"
"""The column with the names of pages and sections."""
_NO_PLACE = {
    "page": "paper and size of the text",
    "page_breaks": "page breaks",
    "borders": "lines of borders()",
}
"""Steps that ``great_tables`` has nothing for, and what a warning calls them."""


class Signs(NamedTuple):
    """What ``great_tables`` gets for bold words and for a new line."""

    bold: tuple[str, str] = "<b>", "</b>"
    line: str = " <br>"
    label: tuple[str, str] | None = None
    """Around a label of several lines. The side follows the first: ``"c"``."""
    raised: tuple[str, str] | None = None
    """Around raised words. Else they are letters such as "ᵃ", which HTML has."""
    leaning: tuple[str, str] | None = None
    """Around words in italics, on each line. Without it they stand upright."""
    above: str | None = None
    """Before the first word of a row with a line above it. HTML has its own lines."""

    def words(self, text: Text) -> str:
        return "".join(map(self._word, text)) if self.raised else plain(text)

    def cell(self, cell: Cell) -> str:
        """The words of a cell, with signs around bold ones for LaTeX.

        ``great_tables`` prints no styles of cells there.
        """
        text = self.words(cell.text)
        if self == HTML or not cell.look.bold:
            return text
        first, last = self.bold
        return "\n".join(first + one + last if one else "" for one in text.split("\n"))

    def _word(self, piece: Piece) -> str:
        raised = self.raised if piece.script == "super" else None
        out = raised[0] + piece.text + raised[1] if raised else plain((piece,))
        if not (self.leaning and piece.look and piece.look.italic):
            return out
        first, last = self.leaning
        return "\n".join(first + one + last if one else "" for one in out.split("\n"))


HTML = Signs()


def convert(one: Ready, steps: Collection[str], signs: Signs = HTML) -> GT:
    """The printed values, their labels, sections, titles, notes and colours.

    ``steps`` are the names of the steps that the report has.
    """
    try:
        from great_tables import GT, loc
    except ImportError as error:
        raise InputError(
            "to_gt() needs the package great_tables: pip install great_tables."
        ) from error
    assert one.data is not None
    says = _kept(one.says, steps)
    # Only a file has the spaces that line numbers up. Here they are in the way.
    lined_up = signs != HTML and says.numbers == "bracket"
    tables = resolve(one.data, says, lined_up=lined_up, fitted=False, divides=False)
    names, stub = says.shown, None
    if not says.in_column and len(names) > 1:
        stub = names[0]
    rows = list(_rows(tables, says, signs))
    columns = {
        name: [signs.cell(row.cells[i]) for _, row in rows]
        for i, name in enumerate(names)
    }
    if signs.above and "groups" in says.lines:
        for i, (_, row) in enumerate(rows):
            if i and all(cell.look.border_top for cell in row.cells):
                columns[names[0]][i] = signs.above + columns[names[0]][i]
    group = GROUP
    while group in columns:
        group += "_"
    grouped = any(label for label, _ in rows)
    if grouped:
        columns[group] = [label for label, _ in rows]
    schema = dict.fromkeys(columns, nw.String())
    library = nw.get_native_namespace(one.data.frame)
    frame = nw.from_dict(columns, schema, backend=library).to_native()
    out = GT(frame, rowname_col=stub, groupname_col=group if grouped else None)
    out = _headed(out, tables[0], says, names, stub, signs)
    for (look, indent), cells in _alike([row for _, row in rows], names, signs).items():
        for name, at in cells.items():
            if name != stub:
                styles = _styles(look, indent)
                out = out.tab_style(styles, loc.body(name, rows=at))
                continue
            if indent:  # its own step, because LaTeX knows no style
                out = out.tab_stub_indent(rows=at, indent=indent)
            if styles := _styles(look, 0):
                out = out.tab_style(styles, loc.stub(rows=at))
    return out.tab_options(stub_indent_length="1em")


def apart(one: Ready) -> list[Ready]:
    """Each page by itself, if their titles, notes or numbers of subjects differ."""
    says = one.says
    if not _named(says) and not _own_numbers(says):
        return [one]
    return [replace(one, says=says.on_pages([i])) for i in range(len(says.leaves))]


def _named(says: Settings) -> set[str]:
    """The titles and notes that name the page, so each page has another text."""
    texts = [(text, "title()") for text in says.titles]
    texts += [(text, "add_footnote()") for text in says.notes]
    now = program()
    return {
        text
        for text, step in texts
        if len({line(text, step, now | dict(leaf.values)) for leaf in says.leaves}) > 1
    }


def _own_numbers(says: Settings) -> bool:
    """Do the numbers of subjects differ between the pages?"""
    counts = [*says.n.values(), *(one.n for one in _every(says.spanners))]
    return any(len(set(lines)) > 1 for lines in counts)


def _kept(says: Settings, steps: Collection[str]) -> Settings:
    """Without what has no place there. A warning names it."""
    lost = [name for step, name in _NO_PLACE.items() if step in steps]
    if says.page_header or says.page_footer:
        lost.append("page header and footer")
    if named := _named(says):
        lost.append("titles and notes that name the page")
        says = replace(
            says,
            titles=tuple(text for text in says.titles if text not in named),
            notes=tuple(text for text in says.notes if text not in named),
            leaves=tuple(replace(leaf, label=leaf.whole) for leaf in says.leaves),
        )
    if _own_numbers(says):
        lost.append("numbers of subjects, which differ between the pages")
        says = replace(says, n={}, spanners=tuple(map(_without_n, says.spanners)))
    if lost:
        warn(f"A great_tables table has no place for: {'; '.join(lost)}.")
    return replace(says, page_header={}, page_footer={}, panels=(), empty_headed=True)


def _every(spanners: Sequence[str | Spanner]) -> Iterator[Spanner]:
    for one in spanners:
        if isinstance(one, Spanner):
            yield one
            yield from _every(one.parts)


def _without_n(one: Spanner) -> Spanner:
    parts = tuple(p if isinstance(p, str) else _without_n(p) for p in one.parts)
    return replace(one, parts=parts, n=())


def _rows(
    tables: Sequence[Table], says: Settings, signs: Signs
) -> Iterator[tuple[str, Row]]:
    """The rows of the data, each with the names of its page and its sections.

    The name of a group has no cells beside it. So if a section has texts in the
    columns, such as its number of subjects, the names of all sections are rows.
    """
    own_rows = any(
        cell.text
        for table in tables
        for row in table.body
        if row.kind == "group"
        for cell in row.cells[1:]
    )
    for table in tables:
        page = [plain(r.cells[0].text) for r in table.header if r.kind == "section"]
        within: list[str] = []
        for row in table.body:
            if row.kind == "group" and own_rows:
                yield ", ".join(page), _divided(row)
            elif row.kind == "group":
                level = row.cells[0].indent
                within = [*within[:level], signs.cell(row.cells[0])]
            elif row.kind == "body":  # a name can go over the cells of the numbers
                yield ", ".join([*page, *within]), _divided(row)
            elif row.kind == "nothing":
                yield ", ".join(page), _divided(row)


def _divided(row: Row) -> Row:
    """With one cell for each column. The text stays in the first one of its cell."""
    cells: list[Cell] = []
    for cell in row.cells:
        cells += [replace(cell, columns=1)]
        cells += [Cell((), cell.look)] * (cell.columns - 1)
    return replace(row, cells=tuple(cells))


def _headed(
    out: GT, table: Table, says: Settings, names: Sequence[str], stub: str | None,
    signs: Signs,
) -> GT:  # fmt: skip
    """With titles, labels and notes."""
    from great_tables import html

    def lines(text: str, side: str = "center") -> Any:
        out = escape(text).replace("\n", signs.line)
        if signs.label and "\n" in text:
            out = signs.label[0] + side[0] + out + signs.label[1]
        return html(out)

    titles = [_marked(line, signs) for line in table.titles]
    if titles:
        rest = html(signs.line.join(titles[1:])) if titles[1:] else None
        out = out.tab_header(html(titles[0]), rest)
    for note in table.notes:
        out = out.tab_source_note(signs.words(note.text))
    if not says.headed:
        return out.tab_options(column_labels_hidden=True)
    labels = table.header[-1].cells
    for name, cell in zip(names, labels, strict=True):
        if name == stub:
            out = out.tab_stubhead(lines(signs.words(cell.text), "left"))
            continue
        align = cell.look.align
        side = align if align in ("center", "right") else "left"
        out = out.cols_label({name: lines(signs.words(cell.text), side)})
        out = out.cols_align(side, name)
    levels = [row for row in table.header if row.kind == "spanner"]
    for level, row in enumerate(reversed(levels)):
        at = 0
        for cell in row.cells:
            under = list(names[at : at + cell.columns])
            at += cell.columns
            if text := signs.words(cell.text):
                name = f"{level}-{at}"
                out = out.tab_spanner(lines(text), under, level=level, id=name)
    return out


def _marked(line: Line, signs: Signs) -> str:
    """A title with the signs of bold text around the words that differ from others."""
    out = ""
    for piece in line.text:
        text = escape(signs.words((piece,))).replace("\n", signs.line)
        alone = piece.look is not None and piece.look.bold and not line.look.bold
        out += signs.bold[0] + text + signs.bold[1] if alone else text
    return out


def _alike(
    rows: Sequence[Row], names: Sequence[str], signs: Signs
) -> dict[tuple[Look, int], dict[str, list[int]]]:
    """The cells of each look that is not the usual one, by column."""
    out: dict[tuple[Look, int], dict[str, list[int]]] = {}
    for i, row in enumerate(rows):
        for name, cell in zip(names, row.cells, strict=True):
            own = cell.look
            look = Look(
                bold=(signs == HTML and own.bold) or None,
                italic=own.italic or None,
                underline=own.underline or None,
                color=own.color,
                background=own.background,
            )
            if look != Look() or cell.indent:
                out.setdefault((look, cell.indent), {}).setdefault(name, []).append(i)
    return out


def _styles(look: Look, indent: int) -> list[Any]:
    from great_tables import style

    said: dict[str, Any] = {}
    if look.bold:
        said["weight"] = "bold"
    if look.italic:
        said["style"] = "italic"
    if look.underline:
        said["decorate"] = "underline"
    if look.color:
        said["color"] = look.color
    out: list[Any] = [style.text(**said)] if said else []
    if look.background:
        out.append(style.fill(look.background))
    if indent:
        out.append(style.css(f"padding-left: {indent}.5em;"))
    return out
