"""Turn the data and the steps of a report into the finished table."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from ._align import NBSP, align
from ._frame import Frame, Mask, as_texts
from ._measure import MIN_WIDTH, em, fit, widest_line, widest_word
from ._model import PLAIN, Border, Cell, Line, Look, Page, Row, Table, Text
from ._text import line, markdown, pieces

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
class Settings:
    """Everything the steps of a report have said so far."""

    columns: tuple[tuple[str, str], ...]
    titles: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    big_n: Mapping[str, Any] = field(default_factory=dict)
    big_n_text: str = "N={n}"
    group: str | None = None
    blank_line: bool = True
    styles: tuple[Style, ...] = ()
    page: Page = field(default_factory=Page)
    empty_text: str = "No data available to report"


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
    label: Text


def resolve(data: Frame, says: Settings) -> Table:
    page = says.page
    shown = [name for name, _ in says.columns if name != says.group]
    labels = dict(says.columns)
    columns = [_column(data, says, name, labels[name]) for name in shown]
    runs, headed, flat = _groups(data, says, columns[0])
    if says.group is not None:
        for i, head in enumerate(headed):
            columns[0].indent[i] += head
    sections = runs if says.blank_line else [0] * data.height
    for column in columns:
        if column.decimal and data.height:
            column.texts = _aligned(column, sections, page)
    widths = _widths(columns, page)
    count = len(columns)
    body = _body(data, says, columns, runs, headed, flat)
    if not data.height:
        text = pieces(says.empty_text, "empty_text")
        body = [Row((Cell(text, Look(align="center"), count),))]
    rule = Border()
    header_look = Look(
        bold=True,
        valign="bottom",
        border_top=rule,
        border_bottom=rule,
        pad_top=3.0,
        pad_bottom=3.0,
    )
    header = tuple(
        Cell(c.label, replace(header_look, align=_side(c.align))) for c in columns
    )
    last = body[-1]
    closed = tuple(
        replace(c, look=replace(c.look, border_bottom=rule)) for c in last.cells
    )
    body[-1] = replace(last, cells=closed, keep=False)
    title = Look(bold=True, align="center")
    note = Look(align="left")
    return Table(
        page=page,
        widths=widths,
        header=(Row(header),),
        body=tuple(body),
        titles=tuple(Line(line(t, "The title"), title) for t in says.titles),
        notes=tuple(Line(line(t, "The footnote"), note) for t in says.notes),
        indent=em(INDENT, page.font) * page.font_size / 1000,
    )


def _side(align_: str) -> Any:
    return "center" if align_ == "decimal" else align_


def _column(data: Frame, says: Settings, name: str, label: str) -> _Column:
    whole: dict[str, Any] = {}
    layers: list[tuple[Mapping[str, Any], Mask | bool]] = []
    for style in says.styles:
        hit = style.hits(name)
        if hit is False:
            continue
        layers.append((style.settings, hit))
        if hit is True:
            whole.update(style.settings)
    automatic = "decimal" if name in data.numeric or name in says.big_n else "left"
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
    n = says.big_n.get(name)
    if n is not None:
        extra = says.big_n_text.replace("{n}", _count(n))
        is_markdown = isinstance(label, markdown)
        label = f"{label}\n{extra}"
        label = markdown(label) if is_markdown else label
    return _Column(
        name=name,
        decimal=side == "decimal",
        align=side,
        width=whole.get("width"),
        texts=texts,
        looks=looks,
        indent=indent,
        label=pieces(label, f"the label of column {name!r}"),
    )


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


def _groups(
    data: Frame, says: Settings, first: _Column
) -> tuple[list[int], list[bool], list[bool]]:
    """For each row: its group, if it stands under a heading, if it is one itself.

    A group of one row whose own label is empty or the same prints as one line.
    """
    height = data.height
    if says.group is None:
        return [0] * height, [False] * height, [False] * height
    texts = as_texts(data.columns[says.group], says.group, None, "")
    runs, at = [], -1
    for i, text in enumerate(texts):
        if i == 0 or text != texts[i - 1]:
            at += 1
        runs.append(at)
    size = [0] * (at + 1)
    for run in runs:
        size[run] += 1
    flat, headed = [], []
    for i, text in enumerate(texts):
        own = first.texts[i].strip()
        alone = size[runs[i]] == 1 and bool(text.strip()) and own in ("", text.strip())
        flat.append(alone)
        headed.append(bool(text.strip()) and not alone)
        if alone:
            first.texts[i] = text
    return runs, headed, flat


def _aligned(column: _Column, sections: Sequence[int], page: Page) -> list[str]:
    fonts = {
        (look.font or page.font, bool(look.bold), bool(look.italic))
        for look, text in zip(column.looks, column.texts, strict=True)
        if text.strip()
    }
    font, bold, italic = fonts.pop() if len(fonts) == 1 else (page.font, False, False)
    space = em(NBSP, font, bold, italic)
    texts = align(
        column.texts, sections, lambda t: round(em(t, font, bold, italic) / space)
    )
    return [
        type(old)(new) if isinstance(old, markdown) else new
        for old, new in zip(column.texts, texts, strict=True)
    ]


def _widths(columns: Sequence[_Column], page: Page) -> tuple[float, ...]:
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

        label = "".join(p.text for p in column.label)
        head = widest_word([label], page.font, True, False) * page.font_size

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
    return fit(natural, least, fixed, page.available)


def _body(
    data: Frame,
    says: Settings,
    columns: Sequence[_Column],
    runs: Sequence[int],
    headed: Sequence[bool],
    flat: Sequence[bool],
) -> list[Row]:
    count = len(columns)
    group = (
        as_texts(data.columns[says.group], says.group, None, "") if says.group else []
    )
    known: dict[tuple[str, bool], Text] = {}

    def text(column: _Column, i: int) -> Text:
        value = column.texts[i]
        key = (value, isinstance(value, markdown))
        if key not in known:
            known[key] = pieces(value, f"column {column.name!r}")
        return known[key]

    rows = []
    for i in range(data.height):
        starts = says.group is not None and (i == 0 or runs[i] != runs[i - 1])
        if starts and i > 0 and says.blank_line:
            rows.append(Row((Cell((), PLAIN, count),), "blank"))
        if starts and headed[i]:
            heading = pieces(group[i], f"column {says.group!r}")
            look = Look(bold=True, align="left")
            rows.append(Row((Cell(heading, look, count),), "group", keep=True))
        rows.append(
            Row(tuple(Cell(text(c, i), c.looks[i], 1, c.indent[i]) for c in columns))
        )
    return rows
