"""The column headers: headings over columns, and the labels under them."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from difflib import get_close_matches
from itertools import groupby

from ._errors import InputError
from ._looks import covers, laid, lined, side_pads
from ._marks import Marks
from ._model import Border, Cell, Look, Row, Text
from ._settings import Settings, Spanner
from ._text import pieces

BASE = Look(bold=True, align="center", valign="bottom", pad_top=3.0, pad_bottom=3.0)

_HIGH = ("pad_top", "pad_bottom")


@dataclass(frozen=True, slots=True)
class Heading:
    """One cell above the labels. Without a text it is only room."""

    text: Text
    columns: tuple[str, ...]
    look: Look
    spanner: Spanner | None = None


def check_spanners(says: Settings, shown: Sequence[str]) -> None:
    """Stop at headings that cannot be printed, and at names of no heading."""
    _side_by_side(says.spanners, shown)
    known = {spanner.label for spanner in every(says.spanners)}
    asked = [(label, "style()") for s in says.styles for label in s.labels]
    asked += [(label, "footnote()") for n in says.marked for label in n.labels]
    for label, step in asked:
        if label not in known:
            near = get_close_matches(label, known, 1, 0.5)
            hint = f" Did you mean {near[0]!r}?" if near else ""
            raise InputError(f"{step}: no spanner has the text {label!r}.{hint}")


def every(spanners: Sequence[str | Spanner]) -> Iterator[Spanner]:
    for spanner in spanners:
        if isinstance(spanner, Spanner):
            yield spanner
            yield from every(spanner.parts)


def _side_by_side(spanners: Sequence[Spanner], shown: Sequence[str]) -> None:
    for spanner in every(spanners):
        at = sorted(shown.index(name) for name in spanner.columns() if name in shown)
        if at and at[-1] - at[0] >= len(at):
            between = [shown[i] for i in range(at[0], at[-1]) if i not in at]
            raise InputError(
                f"spanners(): the columns under {spanner.label!r} do not stand side by "
                f"side. {between[0]!r} is between them. Change the order in columns=."
            )


def levels(
    says: Settings, names: Sequence[str]
) -> list[list[tuple[Spanner | None, tuple[str, ...]]]]:
    """Rows of headings from the top, each with the columns under it."""
    out = []
    level = list(says.spanners)
    above: dict[str, Spanner] = {}
    while level:
        over = {name: spanner for spanner in level for name in spanner.columns()}
        # Columns without a heading are one empty cell if they have the same parent.
        keys = [(n, over.get(n), None if n in over else above.get(n)) for n in names]
        cells = [
            (spanner, tuple(name for name, *_ in some))
            for (spanner, _), some in groupby(keys, lambda key: key[1:])
        ]
        if any(spanner for spanner, _ in cells):
            out.append(cells)
        above |= over
        level = [p for s in level for p in s.parts if isinstance(p, Spanner)]
    return out


def headings(says: Settings, names: Sequence[str], marks: Marks) -> list[list[Heading]]:
    out = []
    for level in levels(says, names):
        cells = []
        for spanner, columns in level:
            text = pieces(spanner.label, "spanners()") if spanner else ()
            if spanner:
                text = marks.add(text, "spanner", spanner.label, *spanner.columns())
            cells.append(Heading(text, columns, _look(says, spanner, columns), spanner))
        out.append(cells)
    return out


def _look(says: Settings, spanner: Spanner | None, columns: tuple[str, ...]) -> Look:
    look = laid(BASE, side_pads(says))
    for style in says.styles:
        named = style.part == "spanner" and spanner and spanner.label in style.labels
        if (named or style.part == "header") and covers(style, columns):
            look = laid(look, _own(style.part, style.columns, style.settings))
    return look


def label_look(says: Settings, name: str, side: str) -> Look:
    """The look of the label of one column."""
    look = laid(BASE, {"align": side, **side_pads(says)})
    for style in says.styles:
        if style.part == "header" and covers(style, (name,)):
            look = laid(look, _own(style.part, style.columns, style.settings))
    return look


def _own(
    part: str, columns: object, said: Mapping[str, object]
) -> Mapping[str, object]:
    """Lines above and below the header as a whole are lines of the table."""
    # A padding that is taken back is that of a header, not that of the body.
    said = {k: BASE.pad_top if v is None and k in _HIGH else v for k, v in said.items()}
    if part != "header" or columns is not None:
        return said
    return {k: v for k, v in said.items() if k not in ("border_top", "border_bottom")}


def rows(
    above: Sequence[Sequence[Heading]],
    labels: Sequence[tuple[Text, Look]],
    lines: Mapping[str, Border],
) -> tuple[Row, ...]:
    """The rows of the header, with the lines of the table."""
    out = []
    for i, level in enumerate((*above, None)):
        top = None if i else lines.get("top")
        if level is None:
            cells = [(text, look, 1) for text, look in labels]
        else:
            cells = [(cell.text, cell.look, len(cell.columns)) for cell in level]
        done = []
        for k, (text, look, count) in enumerate(cells):
            under = lines.get("spanner") if text else None
            done.append(
                Cell(
                    text,
                    lined(
                        look,
                        top=top,
                        bottom=lines.get("header") if level is None else under,
                        left=lines.get("columns" if k else "left"),
                        right=lines.get("right") if k == len(cells) - 1 else None,
                    ),
                    count,
                )
            )
        out.append(Row(tuple(done), "body" if level is None else "spanner"))
    return tuple(out)
