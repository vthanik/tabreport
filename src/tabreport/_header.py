"""The column headers: labels over columns, and the labels under them."""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import groupby

from ._errors import InputError
from ._looks import laid, lined
from ._marks import Marks
from ._model import Border, Cell, Look, Row, Text
from ._settings import Settings, Spanner
from ._text import joined, like, pieces

BASE = Look(bold=True, align="center", valign="bottom", pad_top=3.0, pad_bottom=3.0)


@dataclass(frozen=True, slots=True)
class Label:
    """One cell above the labels. Without a text it is only room."""

    text: Text
    columns: tuple[str, ...]
    look: Look
    spanner: Spanner | None = None


def every(spanners: Sequence[str | Spanner]) -> Iterator[Spanner]:
    for spanner in spanners:
        if isinstance(spanner, Spanner):
            yield spanner
            yield from every(spanner.parts)


def side_by_side(spanners: Sequence[Spanner], shown: Sequence[str]) -> None:
    """Stop at a label with a column of another one between its columns."""
    for spanner in every(spanners):
        at = sorted(shown.index(name) for name in spanner.columns() if name in shown)
        if at and at[-1] - at[0] >= len(at):
            between = [shown[i] for i in range(at[0], at[-1]) if i not in at]
            raise InputError(
                f"column_headers(): the columns under {spanner.label!r} do not stand "
                f"side by side. {between[0]!r} is between them. Name the columns in "
                "one call, in the order in which they are printed."
            )


def levels(
    says: Settings, names: Sequence[str]
) -> list[list[tuple[Spanner | None, tuple[str, ...]]]]:
    """Rows of labels from the top, each with the columns under it."""
    out = []
    level = list(says.spanners)
    above: dict[str, Spanner] = {}
    while level:
        over = {name: spanner for spanner in level for name in spanner.columns()}
        # Columns without a label are one empty cell if they have the same parent.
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


def column_headers(
    says: Settings, names: Sequence[str], marks: Marks, at: int
) -> list[list[Label]]:
    """``at``: the page, which can have numbers of subjects of its own."""
    out = []
    for level in levels(says, names):
        cells = []
        for spanner, columns in level:
            text: Text = ()
            if spanner:
                label = with_n(spanner.label, spanner.n[at] if spanner.n else "")
                text = pieces(label, "column_headers()")
                text = marks.add(text, "spanner", *spanner.path)
            cells.append(Label(text, columns, _look(says, spanner), spanner))
        out.append(cells)
    return out


# ---- the number of subjects ---------------------------------------------------

_PLACE = r"(?<!\{)\{n\}(?!\})"
_INSIDE = re.compile(_PLACE)
_NAMED = rf"\bN[*_]* *= *{_PLACE}"
"""``N = {n}``, also with ``*N*``. Its spaces end no line."""
_WITH_NAME = re.compile(rf"{_NAMED}|{_PLACE}")
_AROUND = re.compile(
    rf" *[(\[][^()\[\]\n]*{_PLACE}[^()\[\]\n]*[)\]]"  # "Placebo (N={n})"
    rf"|\n[^\n]*{_PLACE}[^\n]*"  # a line of its own
    rf"|[ ,;:]*[*_]*{_NAMED}"  # "Placebo, N = {n}"
    rf"| *{_PLACE}"
)


def holds_n(label: str) -> bool:
    """Does the label say itself where N stands? ``{{n}}`` prints ``{n}``."""
    return _INSIDE.search(label) is not None


def filled(label: str, n: str) -> str:
    """The label with its number."""
    new = _WITH_NAME.sub(
        lambda found: found[0].replace(" ", "\u00a0").replace("{n}", n), label
    )
    return like(label, new.replace("{{n}}", "{n}"))


def without_n(label: str) -> str:
    """The name in a label: "Placebo" of ``Placebo (N={n})``."""
    return like(label, _AROUND.sub("", label).strip()) if holds_n(label) else label


def with_n(label: str, n: str) -> str:
    """A label with the line of the number of subjects below it.

    If the number stands in the label itself, ``n`` is the whole label.
    """
    if holds_n(label):
        return n or without_n(label)
    label = filled(label, "")
    return joined([one for one in (label, n) if one])


def _look(says: Settings, spanner: Spanner | None) -> Look:
    look = BASE
    for style in says.styles:
        named = style.part == "spanner" and spanner and spanner.path in style.paths
        if named or (style.part == "header" and style.columns is None):
            look = laid(look, style.settings)
    return look


def label_look(says: Settings, name: str, side: str) -> Look:
    """The look of the label of one column."""
    look = laid(BASE, {"align": side})
    for style in says.styles:
        if style.part == "header" and style.hits(name):
            said = style.settings
            if style.columns is None and (name in says.heads or name in says.groups):
                said = {k: v for k, v in said.items() if k != "align"}
            look = laid(look, said)
    return look


def rows(
    above: Sequence[Sequence[Label]],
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
