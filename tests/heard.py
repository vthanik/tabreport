"""What a screen reader says before each cell, by the rules of the HTML standard.

https://html.spec.whatwg.org/multipage/tables.html, "forming relationships between
data cells and header cells". Every header here has a ``scope``, so the rule for one
without it is not needed, and the reader stops if it meets such a header.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from html.parser import HTMLParser


@dataclass(eq=False)
class Node:
    tag: str
    row: int
    part: int
    hidden: bool
    mark: str
    column: int = 0
    wide: int = 1
    high: int = 1
    scope: str | None = None
    id: str | None = None
    headers: list[str] | None = None
    text: list[str] = field(default_factory=list)

    @property
    def said(self) -> str:
        return " ".join("".join(self.text).split())


class _Cells(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.cells: list[Node] = []
        self.row = self.part = -1
        self.open: Node | None = None
        self.hidden, self.mark = False, ""

    def handle_starttag(self, tag, attrs):
        say = dict(attrs)
        if tag in ("thead", "tbody", "tfoot"):
            self.part += 1
        elif tag == "tr":
            self.row += 1
            self.hidden = "display:none" in (say.get("style") or "")
            self.mark = say.get("class") or ""
        elif tag in ("td", "th"):
            named = say.get("headers")
            self.open = Node(
                tag, self.row, self.part, self.hidden, self.mark,
                wide=int(say.get("colspan", 1)), high=int(say.get("rowspan", 1)),
                scope=say.get("scope"), id=say.get("id"),
                headers=None if named is None else named.split(),
            )  # fmt: skip
            taken = {
                c
                for one in self.cells
                if one.row <= self.row < one.row + one.high and one.part == self.part
                for c in range(one.column, one.column + one.wide)
            }
            self.open.column = next(c for c in range(999) if c not in taken)
            self.cells.append(self.open)

    def handle_data(self, data):
        if self.open:
            self.open.text.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th"):
            self.open = None


def _reaches(head: Node, cell: Node) -> bool:
    assert head.scope, f"{head.said!r} has no scope"
    beside = head.column + head.wide <= cell.column
    over = head.column < cell.column + cell.wide
    over = over and cell.column < head.column + head.wide
    if head.scope == "row":
        return beside and head.row <= cell.row < head.row + head.high
    if head.scope == "col":
        return over and head.row < cell.row
    # "colgroup" would hold for all columns, which stand in one <colgroup> here.
    assert head.scope == "rowgroup"
    below = (head.row, head.column) < (cell.row, cell.column)
    return head.part == cell.part and below and head.column <= cell.column


def heard(html: str, page: int | None = None) -> dict[tuple[str, ...], str]:
    """The text of each data cell by the headers that belong to it.

    ``page``: only what the reader sees on this page of a long table, from 1.
    """
    reader = _Cells()
    reader.feed(html[html.index("<table") : html.index("</table>")])
    cells = reader.cells
    for one in cells if page else ():
        one.hidden = one.part not in (0, page) or one.mark == "trp-gap"
    assert all(one.said for one in cells if one.tag == "th"), "an empty header"
    named = {one.id: one for one in cells if one.id}
    assert len(named) == sum(one.id is not None for one in cells), "an id twice"
    out: dict[tuple[str, ...], str] = {}
    for cell in cells:
        if cell.tag == "th" or not cell.said or cell.hidden:
            continue
        if cell.headers is None:
            heads = [x for x in cells if x.tag == "th" and _reaches(x, cell)]
            heads.sort(key=lambda x: (x.scope == "col", x.row, x.column))
        else:
            heads = [named[one] for one in cell.headers]
            assert all(one.tag == "th" for one in heads)
        key = tuple(x.said for x in heads if x.said and not x.hidden)
        assert key not in out or not key, f"two cells are {key}"
        out[key] = cell.said
    return out
