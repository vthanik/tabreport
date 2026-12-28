"""Turn the data and the steps of a report into the finished table."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import groupby
from typing import Any

from ._align import NBSP, align
from ._errors import InputError
from ._frame import Frame, Mask, as_texts
from ._measure import MIN_WIDTH, em, fit, widest_line, widest_word
from ._model import GREY, PLAIN, Border, Cell, Line, Look, Page, Row, Table, Text
from ._text import clean, line, markdown, pieces

INDENT = "  "
"""One level of indent, as text of the base font."""


@dataclass(frozen=True, slots=True)
class Style:
    """One ``.style()`` step. ``settings`` holds only what the user named."""

    settings: Mapping[str, Any]
    columns: tuple[str, ...] | None = None
    rows: Mask | None = None
    cells: Mapping[str, Mask] | None = None

    def hits(self, column: str) -> Mask | bool:
        if self.cells is not None:
            return self.cells.get(column, False)
        if self.columns is not None and column not in self.columns:
            return False
        return True if self.rows is None else self.rows


@dataclass(frozen=True, slots=True)
class Spanner:
    """A heading over columns, or over other headings."""

    label: str
    parts: tuple[str | Spanner, ...]

    def columns(self) -> Iterator[str]:
        for part in self.parts:
            if isinstance(part, str):
                yield part
            else:
                yield from part.columns()


@dataclass(frozen=True, slots=True)
class Split:
    """One section for each value of a column."""

    column: str
    label: str
    big_n: Mapping[Any, Mapping[str, Any]] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Settings:
    """Everything the steps of a report have said so far."""

    columns: tuple[tuple[str, str], ...]
    titles: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    big_n: Mapping[str, Any] = field(default_factory=dict)
    big_n_text: str = "N={n}"
    group: str | None = None
    blank_line: bool = True
    spanners: tuple[Spanner, ...] = ()
    split: Split | None = None
    styles: tuple[Style, ...] = ()
    page: Page = field(default_factory=Page)
    keep_together: tuple[str, ...] = ()
    continuation: str = ""
    panels: int = 1
    repeat_columns: tuple[str, ...] | None = None
    empty_text: str = "No data available to report"

    @property
    def shown(self) -> list[str]:
        """The columns that are printed, in order."""
        hidden = {self.group, self.split.column if self.split else None}
        return [name for name, _ in self.columns if name not in hidden]


COLUMN_ONLY = ("width", "indent_by", "format", "missing")


@dataclass(slots=True)
class _Column:
    """A column on its way into the finished table."""

    name: str
    decimal: bool
    align: str
    width: float | str | None
    texts: list[str]
    looks: list[Look]
    indent: list[int]
    labels: list[Text]
    """The label in each section."""


@dataclass(frozen=True, slots=True)
class _Section:
    """Rows ``start`` to ``stop`` under one heading, or the whole table."""

    start: int
    stop: int
    value: Any = None
    heading: Text = ()


@dataclass(frozen=True, slots=True)
class _Rows:
    """What each row is, in the order in which the rows are printed."""

    group: list[str]
    run: list[int]
    headed: list[bool]
    flat: list[bool]
    keep: list[bool]


_RULE = Border()
_HEAD = Look(bold=True, align="center", valign="bottom", pad_top=3.0, pad_bottom=3.0)


def resolve(data: Frame, says: Settings) -> tuple[Table, ...]:
    page = says.page
    shown = says.shown
    order, sections = _sections(data, says)
    labels = dict(says.columns)
    columns = [_column(data, says, n, labels[n], order, sections) for n in shown]
    rows = _rows(data, says, columns[0], order, sections)
    for i, head in enumerate(rows.headed):
        columns[0].indent[i] += head
    for column in columns:
        if column.decimal:
            for part in sections:
                here = slice(part.start, part.stop)
                runs = rows.run[here] if says.blank_line else [0] * len(rows.run[here])
                column.texts[here] = _aligned(column, here, runs, page)
    _check_spanners(says.spanners, shown)
    panels = _panels(says, shown)
    widths = _widths(columns, says, panels)
    title = Look(bold=True, align="center")
    note = Look(align="left")
    titles = tuple(Line(line(t, "The title"), title) for t in says.titles)
    notes = tuple(Line(line(t, "The footnote"), note) for t in says.notes)
    indent = em(INDENT, page.font) * page.font_size / 1000
    out = []
    for number, picked in enumerate(panels):
        for at, part in enumerate(sections):
            some = [columns[i] for i in picked]
            out.append(
                Table(
                    page=page,
                    widths=widths[number],
                    header=_header(says, some, at, part),
                    body=_body(says, some, rows, part),
                    titles=titles,
                    notes=notes,
                    indent=indent,
                    continuation=says.continuation,
                    panel=number,
                )
            )
    return tuple(out)


def _sections(data: Frame, says: Settings) -> tuple[list[int], list[_Section]]:
    """The order of the rows, and where each section starts and stops."""
    split = says.split
    if split is None or not data.height:
        return list(range(data.height)), [_Section(0, data.height)]
    found: dict[Any, list[int]] = {}
    for i, value in enumerate(data.columns[split.column]):
        found.setdefault(value, []).append(i)
    order: list[int] = []
    out = []
    for value, rows in found.items():
        names = {
            name: _same(data, name, rows, split.column)
            for name in data.names
            if "{" + name + "}" in split.label
        }
        heading = line(split.label, "split_by(): label=", names)
        out.append(_Section(len(order), len(order) + len(rows), value, heading))
        order += rows
    return order, out


def _same(data: Frame, name: str, rows: Sequence[int], split: str) -> str:
    """The one value of a column in a section, as text."""
    texts = as_texts(data.columns[name], name, None, "")
    values = {texts[i] for i in rows}
    if len(values) > 1:
        raise InputError(
            f"split_by(): {{{name}}} has several values for one value of {split!r}, "
            f"such as {', '.join(map(repr, sorted(values)[:2]))}."
        )
    return clean(values.pop(), f"column {name!r}")


def _panels(says: Settings, shown: Sequence[str]) -> list[list[int]]:
    """The columns that stand side by side on one page, for each such page."""
    again = shown[:1] if says.repeat_columns is None else says.repeat_columns
    rest = [i for i, name in enumerate(shown) if name not in again]
    count = min(says.panels, len(rest))
    if count <= 1:
        return [list(range(len(shown)))]
    fixed = [i for i, name in enumerate(shown) if name in again]
    size, more = divmod(len(rest), count)
    out, at = [], 0
    for number in range(count):
        end = at + size + (number < more)
        out.append(sorted([*fixed, *rest[at:end]]))
        at = end
    return out


# ---- header -----------------------------------------------------------------


def _check_spanners(spanners: Sequence[Spanner], shown: Sequence[str]) -> None:
    for spanner in spanners:
        at = sorted(shown.index(name) for name in spanner.columns() if name in shown)
        if at and at[-1] - at[0] >= len(at):
            between = [shown[i] for i in range(at[0], at[-1]) if i not in at]
            raise InputError(
                f"spanners(): the columns under {spanner.label!r} do not stand side by "
                f"side. {between[0]!r} is between them. Change the order in columns=."
            )
        _check_spanners([p for p in spanner.parts if isinstance(p, Spanner)], shown)


def _levels(says: Settings, names: Sequence[str]) -> list[list[tuple[Text, int]]]:
    """Rows of headings from the top. Each has its text and number of columns."""
    out = []
    level: list[Spanner] = list(says.spanners)
    while level:
        over = {name: spanner for spanner in level for name in spanner.columns()}
        cells: list[tuple[Text, int]] = []
        # A column without a heading stands alone, by its number.
        keys: list[Spanner | int] = [over.get(n, i) for i, n in enumerate(names)]
        for key, group in groupby(keys):
            text = pieces(key.label, "spanners()") if isinstance(key, Spanner) else ()
            cells.append((text, len(list(group))))
        if any(text for text, _ in cells):
            out.append(cells)
        level = [p for s in level for p in s.parts if isinstance(p, Spanner)]
    return out


def _header(
    says: Settings, columns: Sequence[_Column], at: int, part: _Section
) -> tuple[Row, ...]:
    out = []
    if part.heading:
        look = Look(bold=True, align="left")
        out.append(Row((Cell(part.heading, look, len(columns)),), "section"))
    top: Border | None = _RULE
    for level in _levels(says, [c.name for c in columns]):
        blank = replace(_HEAD, border_top=top)
        under = replace(blank, border_bottom=Border(color=GREY))
        cells = (Cell(text, under if text else blank, n) for text, n in level)
        out.append(Row(tuple(cells), "spanner"))
        top = None
    label = replace(_HEAD, border_top=top, border_bottom=_RULE)
    out.append(
        Row(
            tuple(
                Cell(c.labels[at], replace(label, align=_side(c.align)))
                for c in columns
            )
        )
    )
    return tuple(out)


def _side(align_: str) -> Any:
    return "center" if align_ == "decimal" else align_


def _column(
    data: Frame,
    says: Settings,
    name: str,
    label: str,
    order: Sequence[int],
    sections: Sequence[_Section],
) -> _Column:
    whole: dict[str, Any] = {}
    layers: list[tuple[Mapping[str, Any], Mask | bool]] = []
    for style in says.styles:
        hit = style.hits(name)
        if hit is False:
            continue
        layers.append((style.settings, hit))
        if hit is True:
            whole.update(style.settings)
    counts = [says.big_n]
    if says.split:
        own = says.split.big_n
        counts = [{**says.big_n, **own.get(p.value, {})} for p in sections]
    counted = any(name in count for count in counts)
    automatic = "decimal" if name in data.numeric or counted else "left"
    side = whole.get("align") or automatic
    texts = as_texts(
        data.columns[name], name, whole.get("format"), whole.get("missing") or ""
    )
    looks = _looks(layers, side, data.height)
    depth = whole.get("indent_by")
    indent = (
        [max(0, int(v or 0)) for v in data.columns[depth]]
        if depth
        else [0] * data.height
    )
    where = f"the label of column {name!r}"
    return _Column(
        name=name,
        decimal=side == "decimal",
        align=side,
        width=whole.get("width"),
        texts=[texts[i] for i in order],
        looks=[looks[i] for i in order],
        indent=[indent[i] for i in order],
        labels=[
            pieces(_with_n(label, n.get(name), says.big_n_text), where) for n in counts
        ],
    )


def _with_n(label: str, n: Any, text: str) -> str:
    if n is None:
        return label
    out = f"{label}\n{text.replace('{n}', _count(n))}"
    return markdown(out) if isinstance(label, markdown) else out


def _count(n: Any) -> str:
    return str(n) if isinstance(n, str) else f"{n:.15g}"


def _looks(
    layers: Sequence[tuple[Mapping[str, Any], Mask | bool]], side: str, height: int
) -> list[Look]:
    """The look of each cell. Cells that the same steps touch share one."""
    known: dict[tuple[bool, ...], Look] = {}
    out = []
    for i in range(height):
        on = tuple(hit is True or (hit is not False and hit[i]) for _, hit in layers)
        look = known.get(on)
        if look is None:
            said: dict[str, Any] = {}
            for (settings, _), used in zip(layers, on, strict=True):
                if used:
                    said.update(settings)
            for name in COLUMN_ONLY:
                said.pop(name, None)
            said["align"] = _side(said.get("align") or side)
            look = known[on] = Look(**said)
        out.append(look)
    return out


def _rows(
    data: Frame,
    says: Settings,
    first: _Column,
    order: Sequence[int],
    sections: Sequence[_Section],
) -> _Rows:
    """For each row: its group, if it stands under a heading, if it is one itself.

    A group of one row whose own label is empty or the same prints as one line.
    """
    keep = [False] * data.height
    if says.keep_together:
        columns = [data.columns[name] for name in says.keep_together]
        keys = [tuple(column[i] for column in columns) for i in order]
        for part in sections:
            _keep(keep, keys, part)
    if says.group is None:
        no = [False] * data.height
        return _Rows([], [0] * data.height, no, no, keep)
    raw = as_texts(data.columns[says.group], says.group, None, "")
    texts = [raw[i] for i in order]
    starts = {part.start for part in sections}
    runs, at = [], -1
    for i, text in enumerate(texts):
        if i in starts or text != texts[i - 1]:
            at += 1
        runs.append(at)
    size = Counter(runs)
    flat, headed = [], []
    for i, text in enumerate(texts):
        own = first.texts[i].strip()
        alone = size[runs[i]] == 1 and bool(text.strip()) and own in ("", text.strip())
        flat.append(alone)
        headed.append(bool(text.strip()) and not alone)
        if alone:
            first.texts[i] = text
    return _Rows(texts, runs, headed, flat, keep)


def _keep(keep: list[bool], keys: Sequence[object], part: _Section) -> None:
    """Hold the first three and the last two rows of each block together.

    Never the whole block: one that does not fit on the rest of a page would
    leave that page nearly empty.
    """
    start = part.start
    while start < part.stop:
        stop = start + 1
        while stop < part.stop and keys[stop] == keys[start]:
            stop += 1
        for i in range(start, stop - 1):
            keep[i] = i < start + 2 or i == stop - 2
        start = stop


def _aligned(
    column: _Column, here: slice, runs: Sequence[int], page: Page
) -> list[str]:
    old_texts = column.texts[here]
    fonts = {
        (look.font or page.font, bool(look.bold), bool(look.italic))
        for look, text in zip(column.looks[here], old_texts, strict=True)
        if text.strip()
    }
    font, bold, italic = fonts.pop() if len(fonts) == 1 else (page.font, False, False)
    space = em(NBSP, font, bold, italic)
    texts = align(old_texts, runs, lambda t: round(em(t, font, bold, italic) / space))
    return [
        type(old)(new) if isinstance(old, markdown) else new
        for old, new in zip(old_texts, texts, strict=True)
    ]


def _widths(
    columns: Sequence[_Column], says: Settings, panels: Sequence[Sequence[int]]
) -> list[tuple[float, ...]]:
    """The widths of the columns on each of the pages that stand side by side."""
    page = says.page
    pad = 2 * page.pad_side
    natural, least, fixed = [], [], []
    for column in columns:
        by_font: dict[tuple[str, float, bool, bool], set[str]] = {}
        for text, look, depth in zip(
            column.texts, column.looks, column.indent, strict=True
        ):
            font = look.font or page.font, look.size or page.font_size
            key = (*font, bool(look.bold), bool(look.italic))
            plain = "".join(p.text for p in pieces(text, "")) if text else ""
            by_font.setdefault(key, set()).add(NBSP * len(INDENT) * depth + plain)

        labels = ["".join(p.text for p in label) for label in column.labels]
        head = widest_word(labels, page.font, True, False) * page.font_size

        def inches(
            widest: Callable[..., int],
            groups: Mapping[tuple[str, float, bool, bool], set[str]] = by_font,
            head: float = head,
        ) -> float:
            points = max(
                (widest(list(t), f, b, i) * s for (f, s, b, i), t in groups.items()),
                default=0,
            )
            return max((max(points, head) / 1000 + pad) / 72, MIN_WIDTH)

        wide = inches(widest_line)
        width = column.width
        if isinstance(width, str):
            width = float(width[:-1]) / 100 * page.available
        natural.append(wide if width is None else width)
        least.append(wide if column.decimal else inches(widest_word))
        fixed.append(width is not None)
    out = []
    for picked in panels:
        most = [natural[i] for i in picked]
        low = [least[i] for i in picked]
        firm = [fixed[i] for i in picked]
        for level in reversed(_levels(says, [columns[i].name for i in picked])):
            _make_room(level, page, firm, most, low)
        out.append(fit(most, low, firm, page.available))
    return out


def _make_room(
    level: Sequence[tuple[Text, int]],
    page: Page,
    fixed: Sequence[bool],
    *widths: list[float],
) -> None:
    """Widen the columns under a heading whose longest word needs more room."""
    at = 0
    for text, count in level:
        here = range(at, at + count)
        at += count
        loose = [i for i in here if not fixed[i]]
        label = "".join(p.text for p in text)
        word = widest_word([label], page.font, True, False) * page.font_size
        need = (word / 1000 + 2 * page.pad_side) / 72 if text else 0.0
        for sizes in widths:
            more = max(0.0, need - sum(sizes[i] for i in here))
            for i in loose:
                sizes[i] += more / len(loose)


def _body(
    says: Settings, columns: Sequence[_Column], rows: _Rows, part: _Section
) -> tuple[Row, ...]:
    count = len(columns)
    if part.start == part.stop:
        text = pieces(says.empty_text, "empty_text")
        look = Look(align="center", border_bottom=_RULE)
        return (Row((Cell(text, look, count),)),)
    known: dict[tuple[str, bool], Text] = {}

    def text_of(column: _Column, i: int) -> Text:
        value = column.texts[i]
        key = (value, isinstance(value, markdown))
        if key not in known:
            known[key] = pieces(value, f"column {column.name!r}")
        return known[key]

    out = []
    for i in range(part.start, part.stop):
        first = i == part.start
        starts = bool(rows.group) and (first or rows.run[i] != rows.run[i - 1])
        if starts and not first and says.blank_line:
            out.append(Row((Cell((), PLAIN, count),), "blank"))
        if starts and rows.headed[i]:
            heading = pieces(rows.group[i], f"column {says.group!r}")
            look = Look(bold=True, align="left")
            out.append(Row((Cell(heading, look, count),), "group", keep=True))
        cells = (Cell(text_of(c, i), c.looks[i], 1, c.indent[i]) for c in columns)
        out.append(Row(tuple(cells), keep=rows.keep[i]))
    last = out[-1]
    closed = (replace(c, look=replace(c.look, border_bottom=_RULE)) for c in last.cells)
    out[-1] = replace(last, cells=tuple(closed), keep=False)
    return tuple(out)
