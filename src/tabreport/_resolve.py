"""Turn the data and the steps of a report into the finished table."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence, Set
from dataclasses import dataclass, field, replace
from typing import Any

from ._align import NBSP, align
from ._bands import bands
from ._errors import InputError
from ._frame import Frame, Mask, as_texts
from ._header import Heading, check_spanners, headings, label_look, levels, rows
from ._looks import (
    block,
    laid,
    line_looks,
    lined,
    part_look,
    side_pads,
    table_lines,
)
from ._marks import Body, Marks, find_marks
from ._measure import (
    FIGURE,
    MIN_WIDTH,
    SCRIPT_SIZE,
    SYSTEM,
    em,
    family,
    fit,
    generic,
    in_digits,
    in_lines,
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
from ._settings import Settings
from ._text import Markdown, clean, line, merge, pieces

INDENT = "  "
"""One level of indent, as text of the base font."""
FEWEST, MOST = 2, 4
"""Lines of a long label: if the page has room, and if other text must wrap for it."""


@dataclass(slots=True)
class _Column:
    """A column on its way into the finished table."""

    name: str
    decimal: bool
    hangs: bool
    """Centered by ``"auto"``: the stars of a p-value hang behind the value."""
    padded: list[bool]
    """In a decimal column: the rows without another side of their own."""
    number: bool
    """Holds numbers or counts, so its text wraps last."""
    width: float | str | None
    wrap: bool
    texts: list[str]
    looks: list[Look]
    indent: list[int]
    own_indent: bool
    kinds: list[Any]
    """Rows with the same one line up together."""
    labels: list[Text]
    """The label in each section."""
    broken: bool
    """The label has line breaks of its own, which say how wide it is."""
    head: Look
    room: float = 0
    """How wide its lined up numbers are, as in `Cell`."""


@dataclass(frozen=True, slots=True)
class _Section:
    """Rows ``start`` to ``stop`` under one heading, or the whole table."""

    start: int
    stop: int
    value: Any = None
    heading: Text = ()
    note: Text = ()


@dataclass(frozen=True, slots=True)
class _Rows:
    """What each row is, in the order in which the rows are printed."""

    texts: list[list[str]]
    """For each level of groups, the group of the row."""
    starts: list[list[bool]]
    """For each level, whether a heading stands above the row."""
    run: list[int]
    """The number of the group. Between two of them stands the empty line."""
    flat: list[bool]
    """The row prints its group itself, so it needs no heading."""
    keep: list[bool]
    goes_on: list[list[bool]]
    """For each level, whether the group of the row started on an earlier page."""
    above: list[tuple[int, ...]]
    """The rows that this row is indented under."""
    names: dict[str, list[str]] = field(default_factory=dict)
    """The columns that print each group once: the group of every row."""


def resolve(
    data: Frame,
    says: Settings,
    lined_up: bool = True,
    fitted: bool = True,
    known: dict[str, str] | None = None,
    grows: bool = False,
) -> tuple[Table, ...]:
    """``lined_up``: numbers get the spaces that put them below each other.

    ``fitted``: the columns are made as wide as the page allows.

    ``known``: the marks that other tables on the same page have.

    ``grows``: a table that does not fit is wider than the page, as in a picture.
    """
    page = says.page
    shown = says.shown
    check_spanners(says, shown)
    _check_groups(says)
    order, sections = _sections(data, says)
    keep = _kept(data, says, order, sections)
    cuts = [_cut(part, keep, says.rows_per_page) for part in sections]
    texts = dict(says.columns)
    columns = [_column(data, says, n, texts[n], order, sections) for n in shown]
    starts = {part.start for cut in cuts for part in cut}
    found = _rows(data, says, columns, order, sections, starts, keep)
    for column in columns:
        if column.decimal and lined_up:
            for part in sections:
                here = slice(part.start, part.stop)
                runs = found.run[here] if says.blank_line else [0] * len(order[here])
                column.texts[here] = _aligned(column, here, runs, says)
            column.room = _room(column, page.font)
        elif column.hangs and lined_up:
            column.texts = _hung(column, page)
    note = Look(align="left")
    marks = find_marks(
        says,
        shown,
        levels(says, shown),
        Body(order, [(p.start, p.stop) for p in sections], found.starts, found.flat),
        note,
        known,
    )
    for column in columns:
        column.labels = [marks.add(t, "header", column.name) for t in column.labels]
    lines = table_lines(says)
    panels = _panels(says, shown)
    heads = [headings(says, [shown[i] for i in picked], marks) for picked in panels]
    widths = (
        _widths(columns, says, marks, panels, heads, grows)
        if fitted
        else [(MIN_WIDTH,) * len(picked) for picked in panels]
    )
    titles = [line(t, "The title") for t in says.titles]
    if titles:
        titles[-1] = marks.add(titles[-1], "title")
    notes = [line(t, "The footnote") for t in (*says.first_notes, *says.notes)]
    notes += [one.text for one in marks.notes]
    notes += [line(t, "The footnote") for t in says.last_notes]

    def feet(part: _Section, table: float) -> tuple[Line, ...]:
        """The notes below one section. Its own note comes first."""
        texts = [part.note, *notes] if part.note else notes
        looks = line_looks(says, "footnote", note, len(texts))
        below = fitted and says.footnote_place == "table"
        room = table if below else page.available
        return _lines(texts, looks, page, lines.get("footnote"), room)

    fills = _stripes(says, len(order))
    base = replace(
        frame(says, titles),
        indent=em(INDENT, page.font) * page.font_size / 1000,
        continuation=says.continuation,
        place=says.place or "center",
    )
    out = []
    for number, picked in enumerate(panels):
        some = [columns[i] for i in picked]
        for at, part in enumerate(sections):
            header = rows(heads[number], [(c.labels[at], c.head) for c in some], lines)
            if part.heading:
                look = laid(Look(bold=True, align="left"), side_pads(says))
                row = order[part.start] if order else None
                look = lined(part_look(says, "section", look, row))
                text = marks.add(part.heading, "section", at)
                header = (Row((Cell(text, look, len(some)),), "section"), *header)
            # They belong to the header, so that every page has them.
            empty = _empty([c.head.align for c in some], lines)
            header = (*header, *[empty] * says.spacing["header"][1])
            foot = feet(part, sum(widths[number]))
            for more, cut in enumerate(cuts[at]):
                body = _body(
                    says, some, columns[0], found, order, cut, marks, fills, lines
                )
                table = replace(base, widths=widths[number], header=header, body=body)
                out.append(replace(table, notes=foot, panel=number + more))
    return tuple(out)


def frame(says: Settings, titles: Sequence[Text], notes: Sequence[Text] = ()) -> Table:
    """What stands around a table or a figure, with nothing in it yet."""
    bold = Look(bold=True, align="center")
    plain = Look(align="left")
    looks = line_looks(says, "footnote", plain, len(notes)) if notes else []
    return Table(
        page=says.page,
        widths=(),
        titles=_lines(titles, line_looks(says, "title", bold, len(titles)), says.page),
        notes=_lines(notes, looks, says.page, table_lines(says).get("footnote")),
        page_header=bands(
            says.page_header, "page_header", part_look(says, "page_header", PLAIN)
        ),
        page_footer=bands(
            says.page_footer, "page_footer", part_look(says, "page_footer", PLAIN)
        ),
        gaps=_gaps(says),
    )


def notes_page(says: Settings, table: Table) -> Table:
    """The page after ``table`` with the notes that have a page of their own."""
    texts = [line(t, "The footnote") for t in says.own_notes]
    looks = _lines(
        texts,
        [part_look(says, "footnote", Look(align="left"))] * len(texts),
        says.page,
    )
    return replace(
        table,
        widths=(table.page.available,),
        header=(),
        body=tuple(Row((Cell(one.text, one.look),)) for one in looks),
        notes=(),
        panel=0,
        strips=(),
    )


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
    if last.kind == "figure":  # It is as high as the page, to stand in the middle.
        image = last.cells[0].text[0].image
        last = replace(last, height=image.height if image else None)
    body = (*table.body[:-1], replace(last, keep=True), *foot)
    return replace(table, body=body, notes=(), foot=table.foot + len(foot))


def _lines(
    texts: Sequence[Text],
    looks: Sequence[Look],
    page: Page,
    top: Border | None = None,
    room: float | None = None,
) -> tuple[Line, ...]:
    """``room``: how long a line can be, in inches. Else as long as the page allows."""
    looks = block(looks, top)
    most = LONGEST_MARK * 72 * (page.available if room is None else room)
    return tuple(
        Line(text, replace(own, hang=_hang(text, own, page, most)))
        for text, own in zip(texts, looks, strict=True)
    )


LONGEST_MARK = 1 / 4
"""Of the line. A longer first word, such as a web address, is no mark of a note."""


def _hang(text: Text, look: Look, page: Page, most: float) -> float:
    """Where the second word starts, in points. 0 if the first one is no mark."""
    if not look.hanging or look.align not in (None, "left"):
        return 0.0
    out = 0.0
    for piece in text:
        own = merge(look, piece.look)
        first = re.match(r"\S*[ \t]*", piece.text)
        start = first[0] if first else ""
        size = (own.size or page.font_size) * (SCRIPT_SIZE if piece.script else 1)
        wide = em(start, own.font or page.font, bool(own.bold), bool(own.italic))
        out += wide * size / 1000
        if start != start.rstrip():
            return out if out <= most else 0.0
    return 0.0  # one word


def _gaps(says: Settings) -> Gaps:
    """Two parts that ask for the same empty lines get the larger number."""
    above = {part: gap[0] for part, gap in says.spacing.items()}
    below = {part: gap[1] for part, gap in says.spacing.items()}
    return Gaps(
        title_above=above["title"],
        title_below=max(below["title"], above["header"], above["body"]),
        section_above=above["section"],
        section_below=max(below["section"], above["header"], above["body"]),
        notes_above=max(below["body"], above["footnote"]),
    )


def _stripes(says: Settings, height: int) -> list[str | None]:
    """The background of every row of the data, in the printed order."""
    odd, even = says.stripe
    return [even if i % 2 else odd for i in range(height)]


def _check_groups(says: Settings) -> None:
    named = [(one.part, one.columns) for one in says.styles]
    named += [(one.part, one.columns) for one in says.marked]
    for part, columns in named:
        for name in (columns or ()) if part == "group" else ():
            if name not in says.headings:
                raise InputError(
                    f"part='group': column {name!r} does not make group headings. "
                    "Name it in groups()."
                )


def _sections(data: Frame, says: Settings) -> tuple[list[int], list[_Section]]:
    """The order of the rows, and where each section starts and stops."""
    split = says.split
    if split is None or not data.height:
        heading = line(says.section, "section()") if says.section else ()
        return list(range(data.height)), [_Section(0, data.height, heading=heading)]
    found: dict[Any, list[int]] = {}
    for i, value in enumerate(data.columns[split.column]):
        found.setdefault(value, []).append(i)
    order: list[int] = []
    out = []
    for value, picked in found.items():
        names = {
            name: _same(data, name, picked, split.column)
            for name in data.names
            if "{" + name + "}" in split.label + (split.note or "")
        }
        heading = line(split.label, "split_by(): label=", names)
        note = line(split.note, "split_by(): note=", names) if split.note else ()
        stop = len(order) + len(picked)
        out.append(_Section(len(order), stop, value, heading, note))
        order += picked
    return order, out


def _same(data: Frame, name: str, picked: Sequence[int], split: str) -> str:
    """The one value of a column in a section, as text."""
    texts = as_texts(data.columns[name], name, None, "")
    values = {texts[i] for i in picked}
    if len(values) > 1:
        raise InputError(
            f"split_by(): {{{name}}} has several values for one value of {split!r}, "
            f"such as {', '.join(map(repr, sorted(values)[:2]))}."
        )
    return clean(values.pop(), f"column {name!r}")


def _cut(part: _Section, keep: Sequence[bool], most: int | None) -> list[_Section]:
    """A section in parts of ``most`` rows.

    A part ends before a block that stays together, but not if it would then be empty.
    """
    if most is None or part.start == part.stop:
        return [part]
    out, start = [], part.start
    while start < part.stop:
        stop = min(start + most, part.stop)
        early = stop
        while stop < part.stop and early > start and keep[early - 1]:
            early -= 1
        stop = early if early > start else stop
        out.append(replace(part, start=start, stop=stop))
        start = stop
    return out


def _panels(says: Settings, shown: Sequence[str]) -> list[list[int]]:
    """The columns that stand side by side on one page, for each such page."""
    again = shown[:1] if says.repeat_columns is None else says.repeat_columns
    rest = [i for i, name in enumerate(shown) if name not in again]
    fixed = [i for i, name in enumerate(shown) if name in again]
    if not isinstance(says.panels, int):
        _check_panels(says.panels, shown, again)
        return [
            sorted([*fixed, *(shown.index(name) for name in names)])
            for names in says.panels
        ]
    count = min(says.panels, len(rest))
    if count <= 1:
        return [list(range(len(shown)))]
    size, more = divmod(len(rest), count)
    out, at = [], 0
    for number in range(count):
        end = at + size + (number < more)
        out.append(sorted([*fixed, *rest[at:end]]))
        at = end
    return out


def _check_panels(
    panels: Sequence[Sequence[str]], shown: Sequence[str], again: Sequence[str]
) -> None:
    """Every column stands on one page, or on all."""
    named = Counter(name for names in panels for name in names)
    for name, count in named.items():
        if name not in shown:
            raise InputError(f"page(): panels= names {name!r}, which is not shown.")
        if name in again:
            raise InputError(
                f"page(): column {name!r} is on every page already, because of "
                "repeat_columns=. Leave it out of panels=."
            )
        if count > 1:
            raise InputError(f"page(): column {name!r} is on two pages of panels=.")
    for name in shown:
        if name not in named and name not in again:
            raise InputError(f"page(): column {name!r} is on no page of panels=.")


# ---- columns ----------------------------------------------------------------


def _side(align_: str) -> Any:
    return "center" if align_ == "decimal" else align_


_PADDING = str.maketrans("", "", "\u2004\u2007")
"""Spaces as wide as a minus and as a digit, which only line numbers up."""


def _automatic(says: Settings, whole: Mapping[str, Any]) -> str:
    """What ``align="auto"`` means in this column.

    In the usual fonts of files and of a screen the numbers stand in line. In a journal
    font, values with and without a bracket then look as if they had slipped aside.
    """
    font = whole.get("font") or says.page.font
    lined = font == SYSTEM or family(font) == "mono"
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


def _texts(data: Frame, says: Settings, name: str) -> list[str]:
    whole = _whole(says, name)
    missing = whole.get("missing") or ""
    return as_texts(data.columns[name], name, whole.get("format"), missing)


def _column(
    data: Frame,
    says: Settings,
    name: str,
    label: str,
    order: Sequence[int],
    sections: Sequence[_Section],
) -> _Column:
    whole = _whole(says, name)
    counts = [says.show_n]
    if says.split:
        own = says.split.show_n
        counts = [{**says.show_n, **own.get(p.value, {})} for p in sections]
    counted = any(name in count for count in counts)
    usual = "auto" if counted else "left"
    said = whole.get("align") or (says.numbers if name in data.numeric else usual)
    number = name in data.numeric or counted or said == "auto"
    side = _automatic(says, whole) if said == "auto" else said
    says = _with_side(says, side)
    texts = _texts(data, says, name)
    if said == "auto" and side == "center":
        texts = [type(text)(text.translate(_PADDING)) for text in texts]
    looks = _looks(says, name, side, data.height)
    depth, kinds = whole.get("indent_by"), whole.get("align_by")
    indent = (
        [max(0, int(v or 0)) for v in data.columns[depth]]
        if depth
        else [0] * data.height
    )
    where = f"the label of column {name!r}"
    return _Column(
        name=name,
        decimal=side == "decimal",
        hangs=said == "auto" and side == "center",
        padded=[_own_side(says, name, i, side) == "decimal" for i in order],
        number=number,
        width=whole.get("width"),
        wrap=whole.get("wrap") is not False,
        texts=[texts[i] for i in order],
        looks=[looks[i] for i in order],
        indent=[indent[i] for i in order],
        own_indent=depth is not None,
        kinds=[data.columns[kinds][i] if kinds else None for i in order],
        labels=[
            pieces(_with_n(label, n.get(name), says.show_n_text), where) for n in counts
        ],
        broken="\n" in label,
        head=label_look(says, name, _side(side)),
    )


def _with_n(label: str, n: Any, text: str) -> str:
    if n is None or not text:
        return label
    out = f"{label}\n{text.replace('{n}', _count(n))}"
    return Markdown(out) if isinstance(label, Markdown) else out


def _count(n: Any) -> str:
    return str(n) if isinstance(n, str) else f"{n:.15g}"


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
    data: Frame,
    says: Settings,
    columns: Sequence[_Column],
    order: Sequence[int],
    sections: Sequence[_Section],
    pages: Set[int],
    keep: list[bool],
) -> _Rows:
    """Find the groups, and change the columns that show them.

    A group of one row whose own label is empty or the same prints as one line. The
    rows ``pages`` start a page, so their group is printed again.
    """
    height = len(order)
    shown = {column.name for column in columns}
    first = {part.start for part in sections}
    parted = pages - first
    raws = [_texts(data, says, name) for name in says.groups]
    texts = [[raw[i] for i in order] for raw in raws]
    new = [[False] * height for _ in texts]
    goes_on = [[False] * height for _ in texts]
    run, at = [0] * height, -1
    # The number of the last level that an empty line stands between.
    parts = says.groups if isinstance(says.blank_line, bool) else says.blank_line
    apart = max((says.groups.index(name) for name in parts), default=-1)
    gap, gaps = [0] * height, -1
    # Does another group start here that the reader sees? One that only sets an empty
    # line leaves the rows below their heading.
    begins = [False] * height
    for i in range(height):
        changed = said = i in first
        for level, own in enumerate(texts):
            other = own[i] != own[i - 1]
            changed = changed or other
            # A listing prints a name again only below another name that stands there.
            seen = says.display != "column" or says.groups[level] in shown
            said = said or (other and seen)
            new[level][i] = said or i in pages
            goes_on[level][i] = i in parted and not changed
            gaps += changed and level == apart
        begins[i] = said
        at += changed
        run[i], gap[i] = max(at, 0), max(gaps, 0)
    if says.display != "row":
        by_name = {column.name: column for column in columns}
        names = {}
        for level, name in enumerate(says.groups):
            if name in by_name and says.display == "column":
                column = by_name[name]
                names[name] = column.texts
                pairs = zip(column.texts, new[level], strict=True)
                column.texts = [text if start else "" for text, start in pairs]
        above = _above(columns[0], begins)
        return _Rows([], [], gap, [False] * height, keep, [], above, names)
    host = columns[0]
    size = Counter(run)
    flat = [False] * height
    for i in range(height if len(texts) == 1 else 0):
        text, own_label = texts[0][i], host.texts[i].strip()
        if size[run[i]] == 1 and text.strip() and own_label in ("", text.strip()):
            flat[i] = True
            host.texts[i] = text
    starts = [
        [
            start and bool(text.strip()) and not alone
            for start, text, alone in zip(new[level], own, flat, strict=True)
        ]
        for level, own in enumerate(texts)
    ]
    if not host.own_indent:
        for i in range(height):
            if not flat[i]:
                host.indent[i] = sum(bool(own[i].strip()) for own in texts)
    above = _above(host, begins)
    return _Rows(texts, starts, gap, flat, keep, goes_on, above)


def _above(host: _Column, starts: Sequence[bool]) -> list[tuple[int, ...]]:
    """The rows that each row is indented under, inside its group."""
    depths = [
        depth * len(INDENT) + blanks(text) if text.strip() else None
        for depth, text in zip(host.indent, host.texts, strict=True)
    ]
    return parents(depths, starts)


def _kept(
    data: Frame, says: Settings, order: Sequence[int], sections: Sequence[_Section]
) -> list[bool]:
    """Which rows stay on the page of the next row.

    All but the last row of a block do, unless ``keep_rows=`` allows a break in it.
    """
    keep = [False] * len(order)
    if not says.keep_together:
        return keep
    names = says.groups if says.keep_together is True else says.keep_together
    if not names:
        raise InputError("page(keep_together=True) needs groups: add .groups() first.")
    blocks = [data.columns[name] for name in names]
    keys = [tuple(column[i] for column in blocks) for i in order]
    for part in sections:
        start = part.start
        while start < part.stop:
            stop = start + 1
            while stop < part.stop and keys[stop] == keys[start]:
                stop += 1
            keep[start:stop] = together(stop - start, says.keep_rows)
            start = stop
    return keep


def together(size: int, keep_rows: tuple[int, int] | None) -> list[bool]:
    """Which rows of one block stay with the next one."""
    first, last = keep_rows or (size, 1)
    return [i < first - 1 or i >= size - last for i in range(size - 1)] + [False]


def _aligned(
    column: _Column, here: slice, runs: Sequence[int], says: Settings
) -> list[str]:
    page = says.page
    own = column.padded[here]
    old_texts = column.texts[here]
    # Each kind of row in each group is a block of its own.
    known: dict[tuple[int, str], int] = {}
    kinds = [str(kind) for kind in column.kinds[here]]
    pairs = zip(runs, kinds, strict=True)
    blocks = [known.setdefault(pair, len(known)) for pair in pairs]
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
        says.decimal_mark,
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


def _widths(
    columns: Sequence[_Column],
    says: Settings,
    marks: Marks,
    panels: Sequence[Sequence[int]],
    heads: Sequence[Sequence[Sequence[Heading]]],
    grows: bool,
) -> list[tuple[float, ...]]:
    """The widths of the columns on each of the pages that stand side by side."""
    page = says.page
    natural, least, fixed = [], [], []
    better = []  # Lines of the headings, and a date with its time, stay whole.
    for column in columns:
        by_font: dict[tuple[str, float, bool, bool, float], set[str]] = {}
        for i, (text, look, depth) in enumerate(
            zip(column.texts, column.looks, column.indent, strict=True)
        ):
            plain = _plain(pieces(text, "")) if text else ""
            plain += marks.text("body", column.name, i)
            own = by_font.setdefault((*_font(look, page), _pads(look, page)), set())
            own.add(NBSP * len(INDENT) * depth + plain)
        head = _label_width(
            [_plain(label) for label in column.labels], column.head, page
        )
        head += _pads(column.head, page) * 1000

        def inches(
            widest: Callable[..., float],
            groups: Mapping[tuple[str, float, bool, bool, float], set[str]] = by_font,
            head: float = head,
        ) -> float:
            points = max(
                (
                    widest(list(texts), font, bold, italic) * size + pads * 1000
                    for (font, size, bold, italic, pads), texts in groups.items()
                ),
                default=0,
            )
            return max(max(points, head) / 1000 / 72, MIN_WIDTH)

        wide = inches(widest_line)
        lines = _heading_lines(column, page)
        width = column.width
        if isinstance(width, str):
            width = float(width[:-1]) / 100 * page.available
        natural.append(max(wide, lines) if width is None else width)
        whole = column.decimal or not column.wrap
        least.append(wide if whole else inches(widest_word))
        whole = whole or column.number
        better.append(max(wide if whole else inches(widest_value), lines))
        fixed.append(width is not None)
    out = []
    for picked, above in zip(panels, heads, strict=True):
        most = [natural[i] for i in picked]
        low = [least[i] for i in picked]
        firm = [fixed[i] for i in picked]
        # Words wrap first, and numbers only if the table still does not fit.
        parts = [*zip(picked, most, low, firm, strict=True)]
        for firmer in (
            [m if f else better[i] for i, m, _, f in parts],
            [m if f or columns[i].number else w for i, m, w, f in parts],
        ):
            if sum(firmer) <= page.available:
                low = firmer
                break
        else:
            if grows:
                low = [
                    m if f or columns[i].number else better[i] for i, m, _, f in parts
                ]
        for level in reversed(above):
            _make_room(level, page, firm, most, low)
        room = max(page.available, sum(low)) if grows else page.available
        most = _fewer_lines([columns[i] for i in picked], firm, most, room, page)
        out.append(fit(most, low, firm, room, says.full_width))
    return out


def _label_width(labels: Sequence[str], look: Look, page: Page) -> float:
    font, size, bold, italic = _font(look, page)
    return widest_part(labels, font, bold, italic) * size


def _heading_lines(column: _Column, page: Page) -> float:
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
    for most in range(FEWEST, MOST):
        out = [
            wide if firm else max(wide, _in_lines(column, most, page))
            for column, wide, firm in zip(columns, widths, fixed, strict=True)
        ]
        if sum(out) <= room:
            return out
    return widths


def _make_room(
    level: Sequence[Heading], page: Page, fixed: Sequence[bool], *widths: list[float]
) -> None:
    """Widen the columns under a heading whose longest word needs more room."""
    at = 0
    for heading in level:
        here = range(at, at + len(heading.columns))
        at += len(heading.columns)
        loose = [i for i in here if not fixed[i]]
        if not heading.text:
            continue
        points = _label_width([_plain(heading.text)], heading.look, page) / 1000
        need = (points + _pads(heading.look, page)) / 72
        for sizes in widths:
            more = max(0.0, need - sum(sizes[i] for i in here))
            for i in loose:
                sizes[i] += more / len(loose)


# ---- body -------------------------------------------------------------------


def _empty(
    sides: Sequence[Align | None], lines: Mapping[str, Border], fill: str | None = None
) -> Row:
    """An empty row. The lines beside and between the columns go on through it."""
    left, right, between = (lines.get(name) for name in ("left", "right", "columns"))
    if not between:
        look = replace(lined(PLAIN, left=left, right=right), background=fill)
        return Row((Cell((), look, len(sides)),), "blank")
    cells = [
        Cell(
            (Piece("" if k else NBSP),),
            lined(
                Look(align=side, background=fill),
                left=between if k else left,
                right=right if k == len(sides) - 1 else None,
            ),
        )
        for k, side in enumerate(sides)
    ]
    return Row(tuple(cells), "blank")


def _body(
    says: Settings,
    columns: Sequence[_Column],
    host: _Column,
    found: _Rows,
    order: Sequence[int],
    part: _Section,
    marks: Marks,
    fills: Sequence[str | None],
    lines: Mapping[str, Border],
) -> tuple[Row, ...]:
    """The rows of one section. ``host`` is the column under the headings."""
    count = len(columns)
    left, right, bottom = lines.get("left"), lines.get("right"), lines.get("bottom")
    between = lines.get("columns")
    if part.start == part.stop:
        look = Look(align="center")
        look = lined(look, bottom=bottom, left=left, right=right)
        text = pieces(says.empty_text, "page(): empty_text=")
        return (Row((Cell(text, look, count),)),)
    known: dict[tuple[str, bool], Text] = {}
    finished: dict[tuple[int, int, bool, bool, str | None], Look] = {}

    def text_of(column: _Column, i: int) -> Text:
        value = column.texts[i]
        key = (value, isinstance(value, Markdown))
        if key not in known:
            known[key] = pieces(value, f"column {column.name!r}")
        return marks.add(known[key], "body", column.name, i) if marks.at else known[key]

    def look_of(k: int, look: Look, i: int, fill: str | None) -> Look:
        first, last = i == part.start, i == part.stop - 1
        key = (id(look), k, first, last, fill)
        done = finished.get(key)
        if done is None:
            done = lined(
                look,
                top=None if first else lines.get("rows"),
                bottom=bottom if last else None,
                left=between if k else left,
                right=right if k == count - 1 else None,
            )
            if done.background is None and fill is not None:
                done = replace(done, background=fill)
            finished[key] = done
        return done

    def whole(
        text: Text, look: Look, kind: Any, fill: str | None, keep: bool = False
    ) -> Row:
        """A row with one cell."""
        look = lined(look, left=left, right=right)
        if look.background is None and fill is not None:
            look = replace(look, background=fill)
        height = says.row_height if kind == "group" else None
        return Row((Cell(text, look, count),), kind, keep, height)

    heading = laid(Look(bold=True, align="left"), side_pads(says))
    kept: list[Look] = []  # Their id() is a key, so they must stay alive.
    grouped = any(style.part == "group" for style in says.styles)
    more = words(says, bool(found.starts))
    again: dict[int, Row] = {}
    """Rows that others are indented under, as they are printed on the next page."""
    open_: dict[int, Row] = {}
    """The same for the headings, by level."""

    def under(i: int, level: int) -> tuple[Row, ...]:
        """What is printed again above a row, or above a heading of this level."""
        if more is None or found.flat[i]:
            return ()
        levels = enumerate(found.texts[:level])
        return tuple(open_[k] for k, own in levels if own[i].strip())

    def cells_of(i: int) -> tuple[Cell, ...]:
        fill = fills[i]
        looks = [column.looks[i] for column in columns]
        if grouped and found.flat[i]:
            name = says.groups[0]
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
                look_of(k, looks[k], i, fill),
                indent=c.indent[i],
                room=c.room if c.padded[i] else 0,
            )
            for k, c in enumerate(columns)
        ]
        for k, c in enumerate(columns):
            if (c.decimal or c.hangs) and (looks[k].underline or looks[k].strike):
                cells[k] = _spaces_bare(cells[k])
        return tuple(cells)

    def as_first(i: int, row: Row) -> Row | None:
        """The row with the names of its groups, for the top of a page."""
        if says.repeat_groups is False:
            return None
        cells = [*row.cells]
        for k, c in enumerate(columns):
            own = found.names.get(c.name)
            if own and own[i] != c.texts[i]:
                cells[k] = replace(cells[k], text=pieces(own[i], f"column {c.name!r}"))
        changed = tuple(cells) != row.cells
        return replace(row, cells=tuple(cells)) if changed else None

    def rows_above(i: int) -> tuple[Row, ...]:
        if more is None or columns[0] is not host:
            return ()
        for k in found.above[i]:
            if k not in again:
                again[k] = continued(Row(cells_of(k), "body", True), more)
        return tuple(again[k] for k in found.above[i])

    out: list[Row] = []
    for i in range(part.start, part.stop):
        fill = fills[i]
        if says.blank_line and i > part.start and found.run[i] != found.run[i - 1]:
            stays = says.keep_rows is None and found.keep[i - 1]
            sides = [c.looks[i].align for c in columns]
            out.append(replace(_empty(sides, lines, fill), keep=stays))
        for level, starts in enumerate(found.starts):
            if starts[i]:
                name = says.groups[level]
                text = pieces(found.texts[level][i], f"column {name!r}")
                text = marks.add(text, "group", level, i)
                look = _group_look(says, heading, name, order[i])
                depth = sum(bool(own[i].strip()) for own in found.texts[:level])
                row = whole(text, look, "group", fill, True)
                cell = replace(row.cells[0], indent=depth)
                row = replace(row, cells=(cell,), under=under(i, level))
                if more is not None:
                    open_[level] = continued(row, more)
                    row = open_[level] if found.goes_on[level][i] else row
                out.append(row)
        over = rows_above(i)
        if i == part.start:
            out += over
        row = Row(cells_of(i), "body", found.keep[i], says.row_height)
        above = (*under(i, len(found.texts)), *over)
        out.append(replace(row, under=above, first=as_first(i, row)))
    out[-1] = replace(out[-1], keep=False)
    return tuple(out)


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
