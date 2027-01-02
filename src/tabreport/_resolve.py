"""Turn the data and the steps of a report into the finished table."""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from math import inf
from typing import Any

from ._align import NBSP, align, decimal_comma
from ._bands import bands, program
from ._conditions import Mask
from ._frame import Frame
from ._header import (
    Label,
    column_headers,
    label_look,
    levels,
    rows,
    side_by_side,
    with_n,
)
from ._looks import (
    block,
    laid,
    line_looks,
    lined,
    part_look,
)
from ._marks import Body, Marks, find_marks
from ._measure import (
    FIGURE,
    HAIR,
    MIN_WIDTH,
    SCRIPT_SIZE,
    SYSTEM,
    em,
    family,
    fit,
    generic,
    in_digits,
    in_lines,
    squeeze,
    widest_line,
    widest_part,
    widest_value,
    widest_word,
)
from ._model import (
    PLAIN,
    Align,
    Border,
    Cell,
    Gaps,
    Line,
    Look,
    Page,
    Piece,
    Row,
    Strip,
    Table,
    Text,
)
from ._nesting import blanks, continued, parents, words
from ._row_counts import behind
from ._settings import Settings, Spanner
from ._text import Markdown, like, line, merge, pieces, swapped

SECTION = Look(bold=True, align="left")
"""The label of a section."""
INDENT = "  "
"""One level of indent, as text of the base font."""
FEWEST, MOST = 2, 4
"""Lines of a long label: if the page has room, and if other text must wrap for it."""


@dataclass(slots=True)
class _Column:
    """A column on its way into the finished table."""

    name: str
    decimal: bool
    brackets: bool
    """In a journal: room around the numbers puts their brackets below each other."""
    hangs: bool
    """Centered by ``"auto"``: the stars of a p-value hang behind the value."""
    padded: list[bool]
    """The rows whose numbers line up: those without another side of their own."""
    number: bool
    """Holds numbers or counts, so its text wraps last."""
    width: float | str | None
    wrap: bool
    kinds: list[str]
    """What each cell holds, such as a mean. Only cells of one kind line up."""
    texts: list[str]
    looks: list[Look]
    indent: list[int]
    own_indent: bool
    labels: list[Text]
    """The label in each section."""
    broken: bool
    """The label has line breaks of its own, which say how wide it is."""
    sized: bool
    """The number of subjects stands below the label."""
    head: Look
    above: list[tuple[str, Look]] = field(default_factory=list)
    """Texts that stand in this column in the labels of sections."""
    room: float = 0
    """How wide its lined up numbers are, as in `Cell`."""
    lined: bool = False
    """Its numbers have the spaces that line them up."""
    wide: frozenset[int] = frozenset()
    """The rows whose text goes over the next columns, if this one is too narrow."""


@dataclass(frozen=True, slots=True)
class _Section:
    """Rows ``start`` to ``stop`` under one label, or the whole table."""

    start: int
    stop: int
    label: Text = ()
    values: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class _Rows:
    """What each row is, in the order in which the rows are printed."""

    texts: list[list[str]]
    """For each section that has labels, the section of the row."""
    starts: list[list[bool]]
    """For each of them, whether a label stands above the row."""
    run: list[int]
    """The number of the block. Between two of them stands the empty line."""
    flat: list[bool]
    """The row prints its section itself, so it needs no label."""
    keep: list[bool]
    above: list[tuple[int, ...]]
    """The rows that this row is indented under."""
    names: dict[str, list[str]] = field(default_factory=dict)
    """The columns that print each section once: the section of every row."""


def resolve(
    data: Frame,
    says: Settings,
    lined_up: bool = True,
    fitted: bool = True,
    known: dict[str, str] | None = None,
    grows: bool = False,
    divides: bool = True,
) -> tuple[Table, ...]:
    """``lined_up``: numbers get the spaces that put them below each other.

    ``fitted``: the columns are made as wide as the page allows.

    ``known``: the marks that other tables on the same page have.

    ``grows``: a table that does not fit is wider than the page, as in a picture.

    ``divides``: columns that do not fit go on, on the next page.
    """
    page = says.page
    shown = says.shown
    side_by_side(says.spanners, shown)
    order, sections = _sections(says)
    texts = dict(says.columns)
    columns = [_column(data, says, name, texts[name], order) for name in shown]
    host = next(column for column in columns if column.name == says.host)
    found = _rows(says, columns, order, sections)
    for column in columns:
        if column.decimal and lined_up:
            column.lined = True
            for part in sections:
                here = slice(part.start, part.stop)
                column.texts[here] = _aligned(column, here, found.run[here], says)
            column.room = _room(column, page.font)
        elif column.brackets and lined_up:
            column.lined = True
            column.padded = [look.align == "center" for look in column.looks]
        elif column.hangs and lined_up:
            column.texts = _hung(column, page)
    note = Look(align="left")
    marks = find_marks(
        says,
        shown,
        levels(says, shown),
        Body(
            order,
            [(p.start, p.stop) for p in sections],
            found.starts,
            found.flat,
            {one.name: one.texts for one in columns if one.name in says.in_column},
        ),
        note,
        known,
    )
    for column in columns:
        column.labels = [marks.add(t, "header", column.name) for t in column.labels]
        own = {marks.text("body", column.name, i) for i in range(len(order))}
        if column.room and any(own):  # A mark stands behind the numbers.
            widest = max(in_digits(mark, page.font) for mark in own)
            column.room = round(column.room + SCRIPT_SIZE * widest, 1)
    lines, now, short = says.lines, program(), says.last_notes
    host.wide = _wide(says, columns, host, order, marks)
    sizes = _sizes(columns, page, marks)
    plain = [column.texts for column in columns]
    by_bracket = [i for i, one in enumerate(columns) if one.brackets and one.lined]
    if by_bracket:  # Their words have no room, so only the widths of whole lines grow.
        for i in by_bracket:
            columns[i].texts = _at_bracket(columns[i], says)
        most = _sizes(columns, page, marks)
        sizes = replace(most, bare=sizes.bare, least=sizes.least)
    limit = _limit(says)
    divides = divides and fitted and not grows
    firm = [w if f else w + HAIR for w, f in zip(sizes.firm, sizes.fixed, strict=True)]
    panels = _panels(says, shown, firm, limit if divides else None)
    every = range(len(sections))
    heads = [
        [column_headers(says, [shown[i] for i in some], marks, at) for at in every]
        for some in panels
    ]
    widths = (
        _widths(columns, says, sizes, panels, heads, grows, divides)
        if fitted
        else [(MIN_WIDTH,) * len(picked) for picked in panels]
    )
    for i in by_bracket if fitted else ():
        room = min(
            own[picked.index(i)]
            for picked, own in zip(panels, widths, strict=True)
            if i in picked
        )
        columns[i].texts = plain[i]
        columns[i].texts = _at_bracket(columns[i], says, room, marks)
    out = []
    for number, picked in enumerate(panels):
        some = [columns[i] for i in picked]
        sized = zip(some, widths[number], strict=True)
        room = next((w for c, w in sized if c is host), 0.0) if fitted else 0.0
        across = {i for i in host.wide if _needs(host, i, page, marks) > room + 1e-6}
        for at, part in enumerate(sections):
            empty = part.start == part.stop
            headed = says.headed and (says.empty_headed or not empty)
            bare = empty and not headed
            if bare and number:  # The words stand there once.
                continue
            wide = widths[number]
            if empty and fitted:
                wide = _for_words(wide, says)
            labels = [(c.labels[at], c.head) for c in some]
            header = rows(heads[number][at], labels, lines) if headed else ()
            if part.label:
                look = part_look(says, "section", Look(bold=True, align="left"))
                cell = Cell(part.label, look, len(some))
                header = (Row((cell,), "section"), *header)
            around = now | dict(part.values)
            notes = [line(t, "add_footnote()", around) for t in says.notes]
            notes += [one.text for one in marks.notes]
            last = (*short, *says.theme_notes)
            notes += [line(t, "add_footnote()", around) for t in last]
            looks = line_looks(says, "footnote", note, len(notes))
            base = frame(says, [line(t, "title()", part.values) for t in says.titles])
            if bare and "footnote" not in lines:  # No line parts the notes either.
                base = replace(base, gaps=replace(base.gaps, notes_above=1))
            out.append(
                replace(
                    base,
                    indent=em(INDENT, page.font) * page.font_size / 1000,
                    continued=says.continued,
                    sheet=", ".join(part.values.values()),
                    place=says.place or "center",
                    widths=wide,
                    header=header,
                    body=(_nothing(says, len(some), bare),)
                    if empty
                    else _body(says, some, host, found, order, part, marks, across),
                    notes=_lines(notes, looks, lines.get("footnote")),
                    thousands=frozenset(
                        at for at, one in enumerate(some) if one.name in says.thousands
                    ),
                    commas=frozenset(
                        at for at, one in enumerate(some) if one.name in says.commas
                    ),
                    repeated=bool(says.repeated),
                    labels=_labels(says, some),
                    panel=number,
                )
            )
    return tuple(out)


def _labels(says: Settings, columns: Sequence[_Column]) -> int:
    """How many of the first columns name the rows."""
    names = {*says.in_column, says.row_labels}
    return next((k for k, c in enumerate(columns) if c.name not in names), len(columns))


def frame(says: Settings, titles: Sequence[Text], notes: Sequence[Text] = ()) -> Table:
    """What stands around a table or a figure, with nothing in it yet."""
    bold = Look(bold=True, align="center")
    plain = Look(align="left")
    looks = line_looks(says, "footnote", plain, len(notes)) if notes else []
    titles, title_looks = _in_line(says, titles, bold)
    return Table(
        page=says.page,
        widths=(),
        titles=_lines(titles, title_looks),
        notes=_lines(notes, looks, says.lines.get("footnote")),
        page_header=bands(
            says.page_header, "page_header", part_look(says, "page_header", PLAIN)
        ),
        page_footer=bands(
            says.page_footer, "page_footer", part_look(says, "page_footer", PLAIN)
        ),
        gaps=_gaps(says),
    )


def is_number(title: str) -> bool:
    """Is it the number of a table, as "Table 2", "Figure 14.1.1" and "Table 3 A" are?

    An empty line counts too: the title has no number.
    """
    return bool(re.fullmatch(r"\s*(\S+\s+(?=\S*\d)\S+(\s\w)?\s*)?", title))


def _in_line(
    says: Settings, titles: Sequence[Text], base: Look
) -> tuple[Sequence[Text], list[Look]]:
    """The lines of the title and their looks.

    In an article the number of a table and its text share a line.
    """
    looks = line_looks(says, "title", base, len(titles))
    if not says.title_in_line or len(titles) < 2:
        return titles, looks
    if says.title_in_line == "number" and not is_number(_plain(titles[0])):
        return titles, looks
    if not _plain(titles[0]).strip():
        return titles[1:], looks[1:]
    while len(titles) > 1 and not _plain(titles[1]).strip():
        titles, looks = [titles[0], *titles[2:]], [looks[0], *looks[2:]]
    if len(titles) < 2:
        return titles, looks
    number, text, *rest = titles
    *start, last = number
    words = last.text.rstrip(" .:")
    last = replace(
        last, text=words + (" " if words.endswith(("?", "!", "…")) else ". ")
    )
    weight = Look(bold=looks[0].bold)
    first = (replace(one, look=merge(weight, one.look)) for one in (*start, last))
    return [(*first, *text), *rest], looks[1:]


def notes_below(table: Table) -> Table:
    """The notes as the last rows of the table, and not at the bottom of the page."""
    if not table.notes:
        return table
    count = len(table.widths)
    foot = [Row((Cell((), PLAIN, count),), "blank")] * table.gaps.notes_above
    foot += [Row((Cell(note.text, note.look, count),)) for note in table.notes]
    # Notes are never alone on a page.
    foot = [*(replace(row, keep=True) for row in foot[:-1]), foot[-1]]
    if table.strips:
        notes = replace(
            table,
            titles=(),
            notes=(),
            page_header=(),
            page_footer=(),
            strips=(),
            body=tuple(foot),
        )
        return replace(table, notes=(), strips=(*table.strips, Strip((notes,))))
    last = table.body[-1]
    if last.kind == "figure":  # Its row is as high as the page.
        image = last.cells[0].text[0].image
        last = replace(last, height=image.height if image else None)
    body = (*table.body[:-1], replace(last, keep=True), *foot)
    return replace(table, body=body, notes=(), foot=table.foot + len(foot))


def _lines(
    texts: Sequence[Text],
    looks: Sequence[Look],
    top: Border | None = None,
) -> tuple[Line, ...]:
    return tuple(map(Line, texts, block(looks, top)))


def _gaps(says: Settings) -> Gaps:
    """Notes that no line parts from the last row get an empty line above them."""
    apart = "bottom" in says.lines or "footnote" in says.lines
    return Gaps(notes_above=0 if apart else 1)


def _sections(says: Settings) -> tuple[list[int], list[_Section]]:
    """The order of the rows, and where the rows of each page start and stop."""
    order: list[int] = []
    out = []
    for leaf in says.leaves:
        start = len(order)
        order += leaf.rows
        label = pieces(leaf.label, "pages=")
        out.append(_Section(start, len(order), label, leaf.values))
    return order, out


def _limit(says: Settings) -> float:
    """How wide the table can be, in inches."""
    if isinstance(says.width, str):
        return float(says.width[:-1]) / 100 * says.page.available
    return says.page.available if says.width is None else says.width


def _panels(
    says: Settings, shown: Sequence[str], firm: Sequence[float], limit: float | None
) -> list[list[int]]:
    """The columns that stand side by side on one page, for each such page.

    ``firm`` is the least width of each column that breaks no number. Without a
    ``limit``, only what the user said divides the table.
    """
    again = says.repeat_columns or ()
    fixed = [i for i, name in enumerate(shown) if name in again]
    groups = [[shown.index(name) for name in names] for names in says.panels]
    out = []
    for some in groups or [[i for i in range(len(shown)) if i not in fixed]]:
        parts = [some]
        if limit is not None:
            room = limit - sum(firm[i] for i in fixed)
            parts = _divided(says.spanners, shown, some, firm, room)
        out += [sorted([*fixed, *part]) for part in parts]
    return out


def _divided(
    spanners: Sequence[Spanner],
    shown: Sequence[str],
    some: Sequence[int],
    firm: Sequence[float],
    room: float,
) -> list[list[int]]:
    """The columns on as many pages as they need. A label keeps its columns."""
    if sum(firm[i] for i in some) <= room + 1e-6:
        return [list(some)]
    over = {name: spanner.path for spanner in spanners for name in spanner.columns()}
    units: list[list[int]] = []
    for i in some:
        path = over.get(shown[i])
        if units and path and path == over.get(shown[units[-1][-1]]):
            units[-1].append(i)
        else:
            units.append([i])
    out: list[list[int]] = [[]]
    for unit in units:
        whole = sum(firm[i] for i in unit) <= room
        for part in [unit] if whole else [[i] for i in unit]:
            used = sum(firm[i] for i in [*out[-1], *part])
            if out[-1] and used > room + 1e-6:
                out.append([])
            out[-1] += part
    return out


# ---- columns ----------------------------------------------------------------


def _side(align_: str) -> Any:
    return "center" if align_ == "decimal" else align_


_PADDING = str.maketrans("", "", "\u2004\u2007")
"""Spaces as wide as a minus and as a digit, which only line numbers up."""


def _automatic(says: Settings) -> str:
    """How numbers stand if the user says nothing.

    In the usual fonts of files and of a screen the numbers stand in line. In another
    font, values with and without a bracket then look as if they had slipped aside.
    """
    if says.numbers != "decimal":
        return says.numbers
    lined = says.page.font == SYSTEM or family(says.page.font) == "mono"
    return says.numbers if lined else "center"


def _with_side(says: Settings, side: str) -> Settings:
    """The settings with ``side`` instead of ``"auto"``."""
    return replace(
        says,
        styles=tuple(
            replace(one, settings={**one.settings, "align": side})
            if one.settings.get("align") == "auto"
            else one
            for one in says.styles
        ),
    )


def _own_side(says: Settings, name: str, row: int, side: str) -> str:
    """The side of one cell. The last step that names one wins."""
    for style in reversed(says.styles):
        if style.part == "body" and style.settings.get("align"):
            hit = style.hits(name)
            if hit is True or (hit is not False and hit[row]):
                return str(style.settings["align"])
    return side


def _whole(says: Settings, name: str) -> dict[str, Any]:
    """What the styles say about a whole column."""
    out: dict[str, Any] = {}
    for style in says.styles:
        if style.part == "body" and style.hits(name) is True:
            out.update(style.settings)
    return out


_RANGE = re.compile(r"[-+\u2212]?[\d.,]+\s*(?:-|\u2013|to)\s*[-+\u2212]?[\d.,]+")
"""Two numbers, such as the normal range "21 - 169". Broken in two it reads badly."""


def _are_ranges(texts: Sequence[str]) -> bool:
    """Does each cell with a text hold a range?"""
    filled = [text for text in texts if text.strip()]
    return bool(filled) and all(_RANGE.fullmatch(text.strip()) for text in filled)


def _column(
    data: Frame, says: Settings, name: str, label: str, order: Sequence[int]
) -> _Column:
    whole = _whole(says, name)
    said = whole.get("align") or says.sides[name]
    number = name in data.numeric or name in says.n or said == "auto"
    number = number or _are_ranges(says.texts[name])
    side = _automatic(says) if said == "auto" else said
    brackets = side == "bracket"
    side = "center" if brackets else side
    says = _with_side(says, side)
    texts = says.texts[name]
    if said == "auto" and side != "decimal":
        texts = [type(text)(text.translate(_PADDING)) for text in texts]
    looks = _looks(says, name, side, data.height)
    host = name == says.host
    indent = says.indent if host and says.indent else (0,) * data.height
    kinds = says.kinds.get(name, ("",) * data.height)
    lines = says.n.get(name, ("",) * len(says.leaves))
    return _Column(
        name=name,
        decimal=side == "decimal",
        brackets=brackets,
        hangs=said == "auto" and side == "center" and not brackets,
        padded=[_own_side(says, name, i, side) == "decimal" for i in order],
        number=number,
        width=whole.get("width"),
        wrap=whole.get("wrap") is not False,
        kinds=[kinds[i] for i in order],
        texts=[texts[i] for i in order],
        looks=[looks[i] for i in order],
        indent=[indent[i] for i in order],
        own_indent=host and says.indent is not None,
        labels=[
            pieces(_whole_level(with_n(label, n)), f"the label of column {name!r}")
            for n in lines
        ],
        broken="\n" in label,
        sized=any(lines),
        head=label_look(says, name, _side(side)),
    )


def _whole_level(label: str) -> str:
    """No line ends inside "90% CI"."""
    return type(label)(label.replace("% CI", "%\u00a0CI"))


def _looks(says: Settings, name: str, side: str, height: int) -> list[Look]:
    """The look of each cell. Cells that the same steps touch share one."""
    layers: list[tuple[Mapping[str, Any], Mask | bool]] = []
    for style in says.styles:
        if style.part == "body" and (hit := style.hits(name)) is not False:
            layers.append((style.settings, hit))
    known: dict[tuple[bool, ...], Look] = {}
    out = []
    for i in range(height):
        on = tuple(hit is True or (hit is not False and hit[i]) for _, hit in layers)
        look = known.get(on)
        if look is None:
            look = Look(align=_side(side))
            for (settings, _), used in zip(layers, on, strict=True):
                if used:
                    look = laid(look, settings)
            look = known[on] = replace(look, align=_side(look.align or side))
        out.append(look)
    return out


# ---- rows -------------------------------------------------------------------


def _rows(
    says: Settings,
    columns: Sequence[_Column],
    order: Sequence[int],
    sections: Sequence[_Section],
) -> _Rows:
    """Find the sections, and change the columns that show them.

    A section of one row whose own label is empty or the same prints as one line.
    """
    height = len(order)
    first = {part.start for part in sections}
    texts = {name: [says.texts[name][i] for i in order] for name in says.groups}
    starts = {name: [False] * height for name in says.groups}
    run, block, begins = [0] * height, 0, [False] * height
    for i, row in enumerate(order):
        said = i in first
        for name, own in texts.items():
            # A name is printed again only below another name that the reader sees.
            said = said or (own[i] != own[i - 1] and name not in says.unseen)
            starts[name][i] = said
        begins[i] = said
        block += i in first or row in says.apart
        run[i] = block
    keep = _kept(says, order, sections)
    names = {}
    for column in columns:
        if column.name in says.in_column:
            below = says.section_cells.get(column.name, {}).get(column.name, ())
            for i, row in enumerate(order if below else ()):
                column.texts[i] = behind(column.texts[i], below[row])
            # Spaces at the end only part two blocks with one name.
            column.texts = [like(t, t.rstrip(" ")) for t in column.texts]
            names[column.name] = column.texts
            if column.name not in says.repeated:
                pairs = zip(column.texts, starts[column.name], strict=True)
                column.texts = [text if start else "" for text, start in pairs]
    host = next(column for column in columns if column.name == says.host)
    above = [_named(says, name, texts[name], order) for name in says.in_rows]
    flat = [row in says.one_line for row in order]
    for i in (i for i, alone in enumerate(flat) if alone):
        host.texts[i] = above[0][i]
    heads = [
        [
            starts[name][i]
            and not flat[i]
            and bool(own[i].strip() or any(_beside(says, columns, name, order[i])))
            for i in range(height)
        ]
        for name, own in zip(says.in_rows, above, strict=True)
    ]
    for name, own, printed in zip(says.in_rows, above, heads, strict=True):
        for i in (i for i, start in enumerate(printed) if start):
            beside = _beside(says, columns, name, order[i])
            look = _group_look(says, SECTION, name, order[i])
            for column, text in zip(columns, beside, strict=True):
                if text:
                    column.above.append((text, look))
            if any(beside) and columns[0] is host:
                host.above.append((own[i], look))
    for i in range(height):
        if not flat[i]:
            columns[0].indent[i] += sum(bool(own[i].strip()) for own in above)
    return _Rows(above, heads, run, flat, keep, _above(host, begins), names)


def _named(
    says: Settings, section: str, names: list[str], order: Sequence[int]
) -> list[str]:
    """The names of a section, each with the text that stands directly behind it."""
    more = says.section_cells.get(section, {}).get(section)
    if more is None:
        return names
    return [behind(name, more[i]) for name, i in zip(names, order, strict=True)]


def _beside(
    says: Settings, columns: Sequence[_Column], section: str, row: int
) -> list[str]:
    """The text that each column has beside the name of a section."""
    cells = says.section_cells.get(section, {})
    return [cells[c.name][row] if c.name in cells else "" for c in columns]


def _above(host: _Column, starts: Sequence[bool]) -> list[tuple[int, ...]]:
    """The rows that each row is indented under, inside its group."""
    depths = [
        depth * len(INDENT) + blanks(text) if text.strip() else None
        for depth, text in zip(host.indent, host.texts, strict=True)
    ]
    return parents(depths, starts)


def _kept(
    says: Settings, order: Sequence[int], sections: Sequence[_Section]
) -> list[bool]:
    """Which rows stay on the page of the next row: all but the last of a block."""
    keep = [False] * len(order)
    if says.blocks is None:
        return keep
    for part in sections:
        for i in range(part.start, part.stop - 1):
            keep[i] = says.blocks[order[i]] == says.blocks[order[i + 1]]
    return keep


def _aligned(
    column: _Column, here: slice, runs: Sequence[int], says: Settings
) -> list[str]:
    page = says.page
    own = column.padded[here]
    old_texts = column.texts[here]
    # Each kind of row in each block is a block of its own.
    known: dict[tuple[int, str], int] = {}
    kinds = column.kinds[here]
    blocks = [
        known.setdefault(pair, len(known)) for pair in zip(runs, kinds, strict=True)
    ]
    fonts = {
        (look.font or page.font, bool(look.bold), bool(look.italic))
        for look, text, pad in zip(column.looks[here], old_texts, own, strict=True)
        if pad and text.strip()
    }
    font, bold, italic = fonts.pop() if len(fonts) == 1 else (page.font, False, False)
    space = em(NBSP, font, bold, italic)
    # In these fonts a digit is as wide as two spaces, or as one.
    simple = font == SYSTEM or generic(font) or family(font) == "mono"

    def measure(text: str) -> int:
        if simple:
            return round(em(text, font, bold, italic) / space)
        return round(2 * in_digits(text, font))

    texts = align(
        [text if pad else "" for text, pad in zip(old_texts, own, strict=True)],
        blocks,
        measure,
        "," if column.name in says.commas else None,
        kinds,
    )
    if font == SYSTEM or not simple:  # Its spaces are not half as wide as its digits.
        texts = [re.sub(f"{NBSP}{{2,}}", _as_digits, text) for text in texts]
    return [
        old if not pad else type(old)(new) if isinstance(old, Markdown) else new
        for old, new, pad in zip(old_texts, texts, own, strict=True)
    ]


def _room(column: _Column, font: str) -> float:
    """How wide the lined up numbers are, in digits."""
    if family(font) == "mono":
        return 0
    own = zip(column.texts, column.padded, strict=True)
    seen = {
        "".join(p.text for p in pieces(text, ""))
        if isinstance(text, Markdown)
        else text
        for text, pad in own
        if pad
    }
    texts = {line for text in seen for line in text.split("\n")}
    return round(max((in_digits(text, font) for text in texts), default=0), 1)


def _as_digits(room: re.Match[str]) -> str:
    digits, rest = divmod(len(room[0]), 2)
    return FIGURE * digits + NBSP * rest


_BRACKET = re.compile(r"\s+[(\[]")
_FIRST = re.compile(r"[^\s.]*")
_SIGNED = re.compile(r"\d\W*$")
"""A number, perhaps with stars or a percent sign behind it."""


def _at_bracket(
    column: _Column, says: Settings, room: float = inf, marks: Marks | None = None
) -> list[str]:
    """Room around the numbers, so that their brackets stand below each other.

    If no value has a bracket, the decimal points do. Then all numbers are equally wide
    and stand in the middle as one block. A text such as "Not reached" gets no room.

    ``room`` is the width of the column in inches. A value that is wider breaks, so it
    gets no room and the others none because of it.
    """
    page = says.page
    plain = [
        _plain(pieces(text, "")) if isinstance(text, Markdown) else text
        for text in column.texts
    ]
    fonts = [_font(look, page) for look in column.looks]
    free = []
    for i, (look, (_, size, _, _)) in enumerate(zip(column.looks, fonts, strict=True)):
        mark = marks.text("body", column.name, i) if marks else ""
        most = (room * 72 - _pads(look, page)) * 1000 / size
        free.append(most - 2 * SCRIPT_SIZE * em(mark, page.font) + 1)
    any_bracket = any(map(_BRACKET.search, plain))
    comma = column.name in says.commas or decimal_comma(plain)
    parts: list[tuple[float, float] | None] = []
    for i, text in enumerate(plain):
        found = _BRACKET.search(text)
        head = text[: found.start()] if found else text.split(" ")[0].rstrip(",*")
        first = _FIRST.match(swapped(head) if comma else head)
        if not any_bracket and first:
            head = head[: first.end()]
        short = len(head) <= 3 and (found or head == text)  # "NE", "-"
        number = _SIGNED.search(head) if any_bracket else head[-1:].isdigit()
        fits = head and (number or short) and "\n" not in head
        font, _, *bold = fonts[i]
        before, whole = em(head, font, *bold), em(text, font, *bold)
        ours = fits and column.padded[i] and whole <= free[i]
        parts.append((before, whole - before) if ours else None)
    widest = [max((p[side] for p in parts if p), default=0) for side in (0, 1)]
    out = []
    for i, (text, part) in enumerate(zip(column.texts, parts, strict=True)):
        if part:
            left, right = (
                _room_of(m - own, page) for m, own in zip(widest, part, strict=True)
            )
            if sum(part) + em(left + right, page.font) > free[i]:
                return column.texts
            text = type(text)(left + text + right)
        out.append(text)
    return out


def _room_of(width: float, page: Page) -> str:
    """Spaces that are about as wide."""
    room = NBSP * round(width / em(NBSP, page.font))
    if family(page.font) == "mono":  # There a digit is as wide as one space.
        return room
    return re.sub(f"{NBSP}{{2,}}", _as_digits, room)


_STARS = re.compile(r"[^\s*]\*+$")


def _hung(column: _Column, page: Page) -> list[str]:
    """As much room before a value as its stars take behind it.

    So ``2.1*`` and ``2.1***`` have the ``2.1`` in the middle.
    """
    out = []
    for text, look in zip(column.texts, column.looks, strict=True):
        if look.align == "center" and (found := _STARS.search(text)):
            font = look.font or page.font, bool(look.bold), bool(look.italic)
            room = round(em(found[0][1:], *font) / em(NBSP, *font))
            text = type(text)(NBSP * room + text)
        out.append(text)
    return out


# ---- widths -----------------------------------------------------------------


def _plain(text: Text) -> str:
    return "".join(piece.text for piece in text)


def _font(look: Look, page: Page) -> tuple[str, float, bool, bool]:
    size = look.size or page.font_size
    return look.font or page.font, size, bool(look.bold), bool(look.italic)


def _pads(look: Look, page: Page) -> float:
    """The space at both sides of a cell, in points."""
    pads = (look.pad_left, look.pad_right)
    return sum(page.pad_side if pad is None else pad for pad in pads)


@dataclass(frozen=True, slots=True)
class _Sizes:
    """The widths of all columns, in inches."""

    natural: list[float]
    """Every text on one line, with the room that puts brackets below each other."""
    bare: list[float]
    """The same without that room."""
    least: list[float]
    """Every word on one line, but a word wider than the page."""
    better: list[float]
    """Lines of the labels, and a date with its time, stay whole."""
    firm: list[float]
    """Every number on one line, and else every word."""
    fixed: list[bool]
    """The user said how wide."""
    breaks: list[bool]
    """A word can break if the page has no room for it."""


def _sizes(columns: Sequence[_Column], page: Page, marks: Marks) -> _Sizes:
    out = _Sizes([], [], [], [], [], [], [])
    most = page.available * 72
    for column in columns:
        by_font: dict[tuple[str, float, bool, bool, float], set[str]] = {}
        for i, (text, look, depth) in enumerate(
            zip(column.texts, column.looks, column.indent, strict=True)
        ):
            if i in column.wide:
                continue
            plain = _plain(pieces(text, "")) if text else ""
            mark = marks.text("body", column.name, i)
            plain += mark * 2 if column.lined and column.padded[i] else mark
            own = by_font.setdefault((*_font(look, page), _pads(look, page)), set())
            own.add(NBSP * len(INDENT) * depth + plain)
        for text, look in column.above:
            own = by_font.setdefault((*_font(look, page), _pads(look, page)), set())
            own.add(_plain(pieces(text, "")))
        head = _label_width(
            [_plain(label) for label in column.labels], column.head, page
        )
        head += _pads(column.head, page) * 1000

        def inches(
            widest: Callable[..., float],
            groups: Mapping[tuple[str, float, bool, bool, float], set[str]] = by_font,
            head: float = head,
            most: float = inf,
        ) -> float:
            points = max(
                (
                    widest(list(texts), font, bold, italic, (most - pads) * 1000 / size)
                    * size
                    + pads * 1000
                    for (font, size, bold, italic, pads), texts in groups.items()
                ),
                default=0,
            )
            return max(max(points, head) / 1000 / 72, MIN_WIDTH)

        wide = inches(widest_line)
        lines = _label_lines(column, page)
        width = column.width
        if isinstance(width, str):
            width = float(width[:-1]) / 100 * page.available
        out.natural.append(max(wide, lines) if width is None else width)
        out.bare.append(out.natural[-1])
        whole = column.decimal or not column.wrap
        out.least.append(wide if whole else inches(widest_word, most=most))
        whole = whole or column.number
        out.better.append(
            max(wide if whole else inches(widest_value, most=most), lines)
        )
        firm = wide if whole else out.least[-1]
        out.firm.append(firm if width is None else width)
        out.fixed.append(width is not None)
        out.breaks.append(width is None and not (column.decimal or not column.wrap))
    return out


def _wide(
    says: Settings,
    columns: Sequence[_Column],
    host: _Column,
    order: Sequence[int],
    marks: Marks,
) -> frozenset[int]:
    """The rows whose label may go over the next columns, because these are empty."""
    at = next(k for k, column in enumerate(columns) if column is host)
    behind = columns[at + 1 :]
    if not behind or any(column.name in says.in_column for column in behind):
        return frozenset()
    return frozenset(
        i
        for i, row in enumerate(order)
        if row in says.wide
        and not any(
            c.texts[i].strip(f"{NBSP}{FIGURE} ") or marks.text("body", c.name, i)
            for c in behind
        )
    )


def _needs(column: _Column, i: int, page: Page, marks: Marks) -> float:
    """The width of this text on one line, in inches."""
    plain = _plain(pieces(column.texts[i], "")) + marks.text("body", column.name, i)
    font, _, bold, italic = _font(column.looks[i], page)
    plain = NBSP * len(INDENT) * column.indent[i] + plain
    return _inches(widest_line([plain], font, bold, italic), column.looks[i], page)


def _widths(
    columns: Sequence[_Column],
    says: Settings,
    sizes: _Sizes,
    panels: Sequence[Sequence[int]],
    heads: Sequence[Sequence[Sequence[Sequence[Label]]]],
    grows: bool,
    divides: bool,
) -> list[tuple[float, ...]]:
    """The widths of the columns on each of the pages that stand side by side."""
    page, limit = says.page, _limit(says)
    natural, better, firm = sizes.natural, sizes.better, sizes.firm
    out = []
    for picked, above in zip(panels, heads, strict=True):
        most = [natural[i] for i in picked]
        low = [sizes.least[i] for i in picked]
        fixed = [sizes.fixed[i] for i in picked]
        parts = [*zip(picked, most, low, fixed, strict=True)]
        hairs = HAIR * fixed.count(False)
        # Words wrap first, and numbers only if the table still does not fit.
        for firmer in (
            [m if f else better[i] for i, m, _, f in parts],
            [m if f or columns[i].number else w for i, m, w, f in parts],
            [sizes.bare[i] if f or columns[i].number else w for i, _, w, f in parts],
            [firm[i] for i in picked],
        ):
            if sum(firmer) + hairs <= limit + 1e-6:
                low = firmer
                break
        else:
            if grows:
                low = [
                    m if f or columns[i].number else better[i] for i, m, _, f in parts
                ]
        for page_heads in above:
            for level in reversed(page_heads):
                _make_room(level, page, fixed, most, low)
        free = page.available - hairs
        if divides and sum(low) > free:  # Beside the repeated columns.
            low = squeeze(low, [sizes.breaks[i] for i in picked], free)
        room = max(limit, sum(low) + hairs) if grows else limit
        most = _fewer_lines([columns[i] for i in picked], fixed, most, room, page)
        out.append(fit(most, low, fixed, room, says.width is not None))
    return out


def _for_words(widths: tuple[float, ...], says: Settings) -> tuple[float, ...]:
    """Wide enough for the words of a page without data, if the page is."""
    page = says.page
    plain = [_plain(pieces(says.empty_text, "no_data()"))]
    need = widest_line(plain, page.font, False, False) * page.font_size / 1000
    need = min((need + 2 * page.pad_side) / 72 + 0.01, _limit(says))
    more = need / sum(widths)
    return tuple(width * more for width in widths) if more > 1 else widths


def _label_width(labels: Sequence[str], look: Look, page: Page) -> float:
    font, size, bold, italic = _font(look, page)
    most = (page.available * 72 - _pads(look, page)) * 1000 / size
    return widest_part(labels, font, bold, italic, most) * size


def _label_lines(column: _Column, page: Page) -> float:
    """The width that a label needs, in inches.

    Its own line breaks stay, and so does the line of the number of subjects. A label
    without line breaks has at most `MOST` lines, also if other text must wrap for it.
    """
    font, _, bold, italic = _font(column.head, page)
    lines = [_plain(label).split("\n") for label in column.labels]
    whole = [one for own in lines for one in (own if column.broken else own[1:])]
    need = widest_line(whole, font, bold, italic)
    return max(_inches(need, column.head, page), _in_lines(column, MOST, page))


def _inches(width: float, look: Look, page: Page) -> float:
    """A column for text of this width, with the space at both sides."""
    return (width * _font(look, page)[1] / 1000 + _pads(look, page)) / 72


def _in_lines(column: _Column, most: int, page: Page) -> float:
    """The width at which a label without line breaks has no more than ``most``."""
    if column.broken:
        return 0.0
    font, _, bold, italic = _font(column.head, page)
    texts = {_plain(label).split("\n")[0] for label in column.labels}
    need = max(in_lines(text, most, font, bold, italic) for text in texts)
    return _inches(need, column.head, page)


def _fewer_lines(
    columns: Sequence[_Column],
    fixed: Sequence[bool],
    widths: list[float],
    room: float,
    page: Page,
) -> list[float]:
    """Give free room to columns whose labels would break into many lines."""
    # The name above a number of subjects first tries to stay on one line.
    for most in range(FEWEST - 1, MOST):
        lines = [most if column.sized else max(most, FEWEST) for column in columns]
        out = [
            wide if firm else max(wide, _in_lines(column, own, page))
            for column, own, wide, firm in zip(
                columns, lines, widths, fixed, strict=True
            )
        ]
        if sum(out) <= room:
            return out
    return widths


def _make_room(
    level: Sequence[Label], page: Page, fixed: Sequence[bool], *widths: list[float]
) -> None:
    """Widen the columns under a label whose longest word needs more room."""
    at = 0
    for label in level:
        here = range(at, at + len(label.columns))
        at += len(label.columns)
        loose = [i for i in here if not fixed[i]]
        if not label.text:
            continue
        points = _label_width([_plain(label.text)], label.look, page) / 1000
        need = (points + _pads(label.look, page)) / 72
        for sizes in widths:
            more = max(0.0, need - sum(sizes[i] for i in here))
            for i in loose:
                sizes[i] += more / len(loose)


# ---- body -------------------------------------------------------------------


def _empty(sides: Sequence[Align | None], lines: Mapping[str, Border]) -> Row:
    """An empty row. The lines of the table go on through it."""
    left, right, between = (lines.get(name) for name in ("left", "right", "columns"))
    top = lines.get("rows")
    if not between:
        look = lined(PLAIN, top=top, left=left, right=right)
        return Row((Cell((), look, len(sides)),), "blank")
    cells = [
        Cell(
            (Piece("" if k else NBSP),),
            lined(
                Look(align=side),
                top=top,
                left=between if k else left,
                right=right if k == len(sides) - 1 else None,
            ),
        )
        for k, side in enumerate(sides)
    ]
    return Row(tuple(cells), "blank")


def _nothing(says: Settings, count: int, bare: bool) -> Row:
    """The words of a page without data. ``bare``: it has no labels and no lines."""
    sides = () if bare else ("bottom", "left", "right")
    look = lined(Look(align="center"), **{side: says.lines.get(side) for side in sides})
    text = pieces(says.empty_text, "no_data()")
    return Row((Cell(text, look, count),), "nothing")


def _body(
    says: Settings,
    columns: Sequence[_Column],
    host: _Column,
    found: _Rows,
    order: Sequence[int],
    part: _Section,
    marks: Marks,
    across: Collection[int],
) -> tuple[Row, ...]:
    """The rows of one page column. ``host`` is the column that names the rows.

    ``across``: the rows whose name goes over the columns behind it.
    """
    count, lines = len(columns), says.lines
    left, right, bottom = lines.get("left"), lines.get("right"), lines.get("bottom")
    between = lines.get("columns")
    above = None if says.headed else lines.get("top")
    known: dict[tuple[str, bool], Text] = {}
    finished: dict[tuple[int, int, bool, bool, bool], Look] = {}

    def text_of(column: _Column, i: int) -> Text:
        value = column.texts[i]
        key = (value, isinstance(value, Markdown))
        if key not in known:
            known[key] = pieces(value, f"column {column.name!r}")
        mark = marks.text("body", column.name, i)
        if mark and column.lined and column.padded[i] and value.strip(NBSP + FIGURE):
            return _marked(known[key], mark, says.page.font)
        return marks.add(known[key], "body", column.name, i) if mark else known[key]

    def look_of(k: int, look: Look, i: int, begins: bool) -> Look:
        # A group header can stand above the first row with data.
        first, last = i == part.start and not out, i == part.stop - 1
        key = (id(look), k, first, last, begins)
        done = finished.get(key)
        if done is None:
            done = lined(
                look,
                top=above if first else lines.get("groups" if begins else "rows"),
                bottom=bottom if last else None,
                left=between if k else left,
                right=right if k == count - 1 else None,
            )
            finished[key] = done
        return done

    out: list[Row] = []
    kept: list[Look] = []  # Their id() is a key, so they must stay alive.
    grouped = any(style.part == "group" for style in says.styles)
    named = bool(found.starts) or host.own_indent
    more = words(says) if named else None
    again: dict[int, Row] = {}
    """Rows that others are indented under, as they are printed on the next page."""
    open_: dict[int, Row] = {}
    """The same for the labels, by level."""

    def levels_of(i: int, level: int) -> list[int]:
        """The levels above this one that have a label at this row."""
        levels = enumerate(found.texts[:level])
        return [k for k, own in levels if own[i].strip()]

    def under(i: int, level: int) -> tuple[Row, ...]:
        """What is printed again above a row, or above a label of this level."""
        if more is None or found.flat[i]:
            return ()
        return tuple(open_[k] for k in levels_of(i, level))

    def cells_of(i: int, begins: bool = False) -> tuple[Cell, ...]:
        """``begins``: with the line between row groups above it."""
        looks = [column.looks[i] for column in columns]
        if grouped and found.flat[i]:
            name = says.in_rows[0]
            looks = [
                replace(_group_look(says, look, name, order[i]), align=look.align)
                if column is not host
                else _group_look(says, look, name, order[i])
                for look, column in zip(looks, columns, strict=True)
            ]
            kept.extend(looks)
        cells = [
            Cell(
                text_of(c, i),
                look_of(k, looks[k], i, begins),
                indent=c.indent[i],
                room=c.room if c.padded[i] else 0,
            )
            for k, c in enumerate(columns)
        ]
        for k, c in enumerate(columns):
            if (c.decimal or c.hangs) and (looks[k].underline or looks[k].strike):
                cells[k] = _spaces_bare(cells[k])
        at = next((k for k, c in enumerate(columns) if c is host), count)
        if i in across and at < count - 1:
            end = cells[-1].look.border_right
            look = replace(cells[at].look, border_right=end)
            cells[at:] = [replace(cells[at], look=look, columns=count - at)]
        return tuple(cells)

    def as_first(i: int, row: Row) -> Row | None:
        """The row with the names of its groups, for the top of a page."""
        cells = [*row.cells]
        for k, c in enumerate(columns):
            own = found.names.get(c.name)
            if own and own[i] != c.texts[i]:
                cells[k] = replace(cells[k], text=pieces(own[i], f"column {c.name!r}"))
        changed = tuple(cells) != row.cells
        return replace(row, cells=tuple(cells)) if changed else None

    def rows_above(i: int) -> tuple[Row, ...]:
        if more is None or not any(column is host for column in columns):
            return ()
        at = next(k for k, column in enumerate(columns) if column is host)
        for n, k in enumerate(found.above[i]):
            if k not in again:
                row = Row(cells_of(k), "body", True)
                # The names of the sections stand in the first of these rows.
                row = (None if n else as_first(k, row)) or row
                again[k] = continued(row, more, at)
        return tuple(again[k] for k in found.above[i])

    def label_of(
        i: int, level: int, text: Text, alone: bool = False, top: Border | None = None
    ) -> tuple[Cell, ...]:
        """The name of a section, and beside it the texts that belong to it."""
        name = says.in_rows[level]
        look = _group_look(says, SECTION, name, order[i])
        depth = sum(bool(own[i].strip()) for own in found.texts[:level])
        said = [] if alone else _beside(says, columns, name, order[i])
        beside = [pieces(one, "") for one in said]
        wide = next((k for k, one in enumerate(beside) if one), count)
        if wide == 0:  # No column for the name: both in one cell.
            text, wide = (*text, Piece(" "), *beside[0]) if text else beside[0], 1
        end = right if wide == count else None
        cells = [Cell(text, lined(look, top=top, left=left, right=end), wide, depth)]
        for k in range(wide, count):
            own = lined(
                replace(look, align="right" if says.numbers == "right" else "center"),
                top=top,
                left=between,
                right=right if k == count - 1 else None,
            )
            cells.append(Cell(beside[k], own))
        return tuple(cells)

    main = next((k for k, c in enumerate(columns) if c is host), None)
    aside = [
        (k, found.names[c.name]) for k, c in enumerate(columns) if c.name in found.names
    ]
    stands: dict[int, tuple[int, int]] = {}
    """Where the label of each level stands, and below where that of each row."""
    printed: dict[int, tuple[int, int]] = {}
    last: dict[int, tuple[int, int]] = {}
    """And the last name in each column of groups."""

    def heads(i: int) -> tuple[tuple[int, int], ...]:
        """The labels that hold for a row and stand above it."""
        levels = [] if found.flat[i] else levels_of(i, len(found.texts))
        over = [stands[k] for k in levels]
        names = [last[k] for k, own in aside if own[i] != columns[k].texts[i]]
        return (*over, *names, *(printed[k] for k in found.above[i] if k in printed))

    for i in range(part.start, part.stop):
        if i > part.start and found.run[i] != found.run[i - 1]:
            sides = [c.looks[i].align for c in columns]
            out.append(replace(_empty(sides, lines), keep=found.keep[i - 1]))
        begins = order[i] in says.ruled
        for level, starts in enumerate(found.starts):
            if starts[i]:
                name = says.in_rows[level]
                text = pieces(found.texts[level][i], f"column {name!r}")
                text = marks.add(text, "group", level, i)
                top = above if not out else lines.get("groups" if begins else "rows")
                cells, begins = label_of(i, level, text, top=top), False
                over = under(i, level)
                higher = tuple(stands[k] for k in levels_of(i, level))
                row = Row(cells, "group", True, under=over, heads=higher)
                if more is not None:
                    top = lines.get("rows") if level else None
                    cells = label_of(i, level, text, alone=True, top=top)
                    row_ = replace(row, cells=cells)
                    open_[level] = continued(row_, more)
                stands[level] = len(out), 0
                out.append(row)
        over = rows_above(i)
        if i == part.start:
            for k in found.above[i] if over else ():
                printed[k] = len(out), main or 0
                out.append(again[k])
        row = Row(cells_of(i, begins), "body", found.keep[i])
        whole = (*under(i, len(found.texts)), *over)
        first = None if over else as_first(i, row)
        last |= {k: (len(out), k) for k, _ in aside if columns[k].texts[i].strip()}
        if main is not None:
            printed[i] = len(out), main
        out.append(replace(row, under=whole, first=first, heads=heads(i)))
    out[-1] = replace(out[-1], keep=False)
    return tuple(out)


def _marked(text: Text, mark: str, font: str) -> Text:
    """The mark directly behind the number, and not behind the spaces that line it up.

    As much room stands before the number, so that it stays below the others.
    """
    *first, last = text
    number = last.text.rstrip(NBSP + FIGURE)
    room = NBSP * max(1, round(em(mark, font) / em(NBSP, font)))
    parts = (
        Piece(room, script="super"),
        *first,
        replace(last, text=number),
        Piece(mark, script="super"),
        replace(last, text=last.text[len(number) :]),
    )
    return tuple(part for part in parts if part.text)


def _spaces_bare(cell: Cell) -> Cell:
    """Draw no line under or through the spaces that line numbers up."""
    under, strike = cell.look.underline, cell.look.strike
    out: list[Piece] = []
    for piece in cell.text:
        own = replace(piece.look or Look(), underline=under, strike=strike)
        body = piece.text.strip(NBSP + FIGURE)
        before, _, after = piece.text.partition(body) if body else (piece.text, "", "")
        parts = (Piece(before), replace(piece, text=body, look=own), Piece(after))
        out += [part for part in parts if part.text]
    look = replace(cell.look, underline=None, strike=None)
    return replace(cell, text=tuple(out), look=look)


def _group_look(says: Settings, look: Look, name: str, row: int) -> Look:
    for style in says.styles:
        hit = style.part == "group" and style.hits(name)
        if hit is True or (hit and hit[row]):
            look = laid(look, style.settings)
    return look
