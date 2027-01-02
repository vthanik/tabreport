"""Which header belongs to which cell, for people who hear a table.

In a simple table ``scope`` says it: a header holds for its row or its column. Below a
label such as ``Week 8`` or ``Sex`` that is not enough, because a label of a group
holds for all rows up to the end, also below the next label. There each cell names its
headers itself, with ``headers``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from zlib import crc32

from .._model import Cell, Row, Table

Marks = list[tuple[str, str]]
"""The tag and the attributes of each cell of a row."""
Place = tuple[int, int]


def plain(row: Row, tag: str = "td") -> Marks:
    """Cells that no header names.

    A header over several columns is a ``col`` too. ``colgroup`` would hold for all
    columns of the table, because they stand in one ``<colgroup>``.
    """
    return [(tag, ' scope="col"' * (tag == "th"))] * len(row.cells)


class Headers:
    """The headers of one table."""

    def __init__(self, table: Table, header: Sequence[Row]) -> None:
        self.table, self.header = table, header
        self.linked = any(row.heads for row in table.body)
        self.key = self._key() if self.linked else ""
        self.columns: list[list[str]] = [[] for _ in table.widths]
        self.named = {place for row in table.body for place in row.heads}
        """Where the labels stand that hold for other rows too."""
        for y, row in enumerate(header):
            for x, cell in _places(row):
                if _is_header(row, cell):
                    for column in self.columns[x : x + cell.columns]:
                        column.append(f"{self.key}h{y}-{x}")

    def _key(self) -> str:
        """Another one for each table on a web page.

        Only the same table twice gets it twice, and there the headers are the same.
        """
        table = self.table
        texts = [table.about, *(c.plain for r in table.header for c in r.cells)]
        texts += [c.plain for r in table.body for c in r.cells]
        return f"t{crc32(chr(0).join(texts).encode()):08x}"

    def top(self, y: int) -> Marks:
        """A row of the header."""
        row = self.header[y]
        return [
            (tag, text + f' id="{self.key}h{y}-{x}"' * (self.linked and tag == "th"))
            for (x, cell), (tag, text) in zip(
                _places(row), plain(row, "th"), strict=True
            )
            for tag, text in [(tag, text) if _is_header(row, cell) else ("td", "")]
        ]

    def body(
        self, y: int, again: Mapping[Place, str] = {}, first: Row | None = None
    ) -> Marks:
        """A row of the body.

        ``again``: the labels that its page prints once more, and their ids. ``first``:
        the same row at the top of a page, with the names of its groups.
        """
        row, mark = first or self.table.body[y], "a" if first else ""
        cells = _places(row)
        own = {x: self._id((y, x), mark) for x, c in cells if self._is_label(y, x, c)}
        heads = self.table.body[y].heads
        if first:  # It has the names in columns itself.
            heads = tuple(place for place in heads if self._is_above(place))
        over = []
        for place in heads:  # from the outside, as they are heard
            over += [self._id(place), *([again[place]] if place in again else [])]
        scope = "rowgroup" if row.kind == "group" else "row"
        out = []
        for x, cell in cells:
            if x in own:
                out.append(self._label(scope, own[x]))
            elif self.linked and (cell.plain.strip() or self._is_result(row, x)):
                names = " ".join((*over, *own.values(), *self.columns[x]))
                out.append(("td", f' headers="{names}"'))
            else:
                out.append(("td", ""))
        return out

    def again(self, y: int) -> tuple[list[Marks], dict[Place, str]]:
        """The labels that a page starting with row ``y`` prints once more."""
        row = self.table.body[y]
        above = [place for place in row.heads if self._is_above(place)]
        ids = {place: self._id(place, f"a{y}") for place in above}
        rows = [
            [
                self._label("rowgroup" if one.kind == "group" else "row", ids[place])
                if x == place[1]
                else ("td", "")
                for x, _ in _places(one)
            ]
            for one, place in zip(row.under, above, strict=bool(row.under))
        ]
        if row.first:
            # The row itself is hidden then, so its own labels count from there too.
            names = [p for p in row.heads if p not in ids]
            names += [(y, x) for x in range(self.table.labels)]
            ids |= {place: self._id((y, place[1]), "a") for place in names}
        return rows, ids

    def _label(self, scope: str, name: str) -> tuple[str, str]:
        return "th", f' scope="{scope}"' + f' id="{name}"' * self.linked

    def _id(self, place: Place, mark: str = "") -> str:
        return f"{self.key}r{place[0]}-{place[1]}{mark}"

    def _is_above(self, place: Place) -> bool:
        """Is it a row above, and not a name in a column of its own?"""
        row = self.table.body[place[0]]
        return row.kind == "group" or place[1] >= self.table.labels - 1

    def _is_result(self, row: Row, x: int) -> bool:
        """Also if it is empty: a reader who stops there must hear where it is."""
        return row.kind == "body" and x >= self.table.labels

    def _is_label(self, y: int, x: int, cell: Cell) -> bool:
        return bool(cell.plain.strip()) and (
            x < self.table.labels or (y, x) in self.named
        )


def _places(row: Row) -> list[tuple[int, Cell]]:
    """Each cell with its first column."""
    out, x = [], 0
    for cell in row.cells:
        out.append((x, cell))
        x += cell.columns
    return out


def _is_header(row: Row, cell: Cell) -> bool:
    return row.kind != "title" and bool(cell.plain.strip())
