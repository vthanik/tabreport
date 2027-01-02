"""A long table on the screen, page by page.

No program runs in the page: many notebooks do not allow one. Each page has a hidden
radio button, and the rules in one style sheet show the rows of the chosen one. All
rows are there once. A rule only hides rows while a button is chosen, so a notebook
that takes the buttons or the style sheet away shows the whole table, and so does a
printer.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from zlib import crc32

from .._model import Row, Table

LONG = 100
"""A table with more rows is shown in pages, if the user says nothing."""
ROWS = 50
"""The rows of such a page."""
DATA = ("body", "nothing")
"""The kinds of rows that count. A page without data counts as one."""

NAME = "\0"
"""Stands for the start of each id until the whole HTML is known. No text has it."""
_shown: Counter[int] = Counter()
"""How often this program has shown each long table."""

_HIDDEN = "display:none"
_INK = "#212529"


@dataclass(frozen=True, slots=True)
class Part:
    """Rows ``start`` to ``stop`` of a body, which are on one page."""

    name: str
    start: int
    stop: int
    first: int
    """The number of its first row of data in the whole report, from 1."""
    last: int


@dataclass(frozen=True, slots=True)
class Pages:
    """The pages of a report: the parts of each of its tables."""

    name: str
    tables: tuple[tuple[Part, ...], ...]

    @property
    def parts(self) -> list[Part]:
        return [part for parts in self.tables for part in parts]


def pages(tables: Sequence[Table]) -> Pages | None:
    """The pages, or None if the tables are shown whole. Each table starts a page."""
    count = sum(row.kind in DATA for table in tables for row in _rows(table))
    if count <= LONG:
        return None
    name = NAME
    out: list[tuple[Part, ...]] = []
    number, done = 0, 0
    for table in tables:
        parts = []
        for start, stop, rows in _cut(_rows(table), ROWS):
            number += 1
            parts.append(Part(f"{name}-{number}", start, stop, done + 1, done + rows))
            done += rows
        out.append(tuple(parts))
    return Pages(name, tuple(out)) if number > 1 else None


def named(html: str) -> str:
    """The HTML with a name of its own, which comes from its text.

    The same program gives the same names, so that a notebook that runs from the start
    does not change. A table that is shown again gets other ones: else the buttons of
    the second copy would turn the pages of the first.
    """
    own = crc32(html.encode())
    _shown[own] += 1
    again = crc32(str(_shown[own]).encode(), own)
    return html.replace(NAME, f"trp{again:08x}")


def _rows(table: Table) -> tuple[Row, ...]:
    return table.body[: len(table.body) - table.foot]


def _cut(rows: Sequence[Row], size: int) -> Iterator[tuple[int, int, int]]:
    """Start and stop of each page, and how many rows of data it has.

    A label and an empty line stay with the row below them, and rows that share a
    cell stay together.
    """
    blocks: list[list[int]] = []
    for i, row in enumerate(rows):
        if row.kind not in DATA:
            continue
        if blocks and any(cell.rows == 0 for cell in row.cells):
            blocks[-1][0], blocks[-1][1] = i + 1, blocks[-1][1] + 1
        else:
            blocks.append([i + 1, 1])
    start = stop = count = 0
    for end, more in blocks:
        if count and count + more > size:
            yield start, stop, count
            start, count = stop, 0
        stop, count = end, count + more
    yield start, len(rows), count


# ---- the style sheet and the buttons ------------------------------------------

_LOOK = f"""
{{it}}{{{{position:relative;background:#FFFFFF;color:{_INK}}}}}
{{it}}>input{{{{display:block!important;position:absolute;left:50%;bottom:1em;width:1px;
height:1px;margin:0;opacity:0;pointer-events:none}}}}
{{all}}:checked~input{{{{display:none!important}}}}
{{all}}:checked~.trp-bar.{{name}}-all{{{{display:flex!important}}}}
{{it}} .trp-bar{{{{flex-wrap:wrap;justify-content:center;align-items:center;gap:4px;
padding:12px 4px 6px;font:12px/1.4 Arial,Helvetica,sans-serif;color:{_INK}}}}}
{{it}} .trp-bar>*{{{{box-sizing:border-box;min-width:2.2em;margin:0;padding:3px 7px;
border:1px solid transparent;border-radius:3px;text-align:center;font:inherit;
color:{_INK}}}}}
{{it}} .trp-bar>*::before{{{{content:attr(data-said)}}}}
{{it}} .trp-bar>label{{{{border-color:#B4BAC1;background:#FFFFFF;cursor:pointer;
user-select:none}}}}
{{it}} .trp-bar>label:hover{{{{text-decoration:underline}}}}
{{it}} .trp-bar>.trp-now{{{{border-color:{_INK};font-weight:bold}}}}
{{it}} .trp-bar>.trp-out{{{{visibility:hidden}}}}
{{it}} .trp-bar>.trp-rows{{{{margin:0 4px}}}}
{{it}}>[type=radio]:focus-visible~.trp-bar .trp-now,
{{all}}:focus-visible~.trp-bar .trp-switch{{{{outline:3px solid #0B57D0;
outline-offset:2px}}}}
{{any}}.tabreport .trp-again{{{{display:table-row!important}}}}
{{any}}.tabreport .trp-gap{{{{display:none}}}}
"""


def around(pages: Pages, inner: str, line: str) -> str:
    """The tables with their buttons. ``line`` is the last line of the table."""
    name, parts = pages.name, pages.parts
    everything = f"#{name}-all"
    on = f"{everything}:not(:checked)~"
    rules = [
        _LOOK.format(
            it=f"#{name}", all=everything, name=name, any=f"{on}input:checked~"
        ).replace("\n", "")
    ]
    if line:
        end = f"tbody.trp-cut{{border-bottom:{line}!important}}"
        rules.append(f"{on}input:checked~.tabreport {end}")
    for part in parts:
        own, chosen = part.name, f"{on}#{part.name}:checked~"
        if len(pages.tables) > 1:
            rules.append(f"{chosen}.tabreport:not(.{own}){{display:none}}")
        rest = f"tbody:not(.{own}):not(.trp-on)"
        rules.append(f"{chosen}.tabreport {rest}{{display:none}}")
        rules.append(f"{chosen}.trp-bar.{own}{{display:flex!important}}")
    buttons = [_input("checkbox", f"{name}-all", "Show all rows")]
    for k, part in enumerate(parts, 1):
        said = f"Page {k}, rows {part.first} to {part.last}"
        extra = f' name="{name}"{" checked" * (k == 1)}'
        buttons.append(_input("radio", part.name, said, extra))
    bars = [_bar(pages, k) for k in range(len(parts))]
    total = _rows_said(1, parts[-1].last, parts)
    bars.append(_box(f"{name}-all", total + _switch(name, "Show pages")))
    return (
        f'<div id="{name}" class="trp"><style>@media screen{{{"".join(rules)}}}</style>'
        f"{''.join(buttons)}{inner}{''.join(bars)}</div>"
    )


def _input(kind: str, name: str, said: str, extra: str = "") -> str:
    # Without the name with "lm", JupyterLab takes the arrow keys for itself.
    return (
        f'<input type="{kind}" id="{name}" aria-label="{said}"{extra} '
        f'data-lm-suppress-shortcuts="true" style="{_HIDDEN}">'
    )


def _box(name: str, inner: str) -> str:
    # Not the attribute "hidden": the style sheet of marimo never shows that again.
    return f'<div class="trp-bar {name}" style="{_HIDDEN}">{inner}</div>'


def _word(tag: str, text: str) -> str:
    """Text that only the style sheet prints. Without that, nobody needs it."""
    return f'<{tag} data-said="{text}"></{tag.split()[0]}>'


def _switch(name: str, text: str) -> str:
    return _word(f'label class="trp-switch" for="{name}-all"', text)


def _rows_said(first: int, last: int, parts: Sequence[Part]) -> str:
    rows = f"Row {first}" if first == last else f"Rows {first} to {last}"
    return _word('span class="trp-rows"', f"{rows} of {parts[-1].last}")


def _bar(pages: Pages, at: int) -> str:
    """The buttons of one page. Next stays in one place, to be clicked again."""
    parts = pages.parts
    last = len(parts) - 1

    def go(to: int, text: str) -> str:
        if to == at or not 0 <= to <= last:
            return _word('span class="trp-out"', text)
        return _word(f'label for="{parts[to].name}"', text)

    numbers = "".join(
        _word("span", "...")
        if k is None
        else _word('span class="trp-now"', str(k + 1))
        if k == at
        else go(k, str(k + 1))
        for k in _numbers(at, last)
    )
    said = _rows_said(parts[at].first, parts[at].last, parts)
    return _box(
        parts[at].name,
        f"{go(0, 'First')}{go(at - 1, 'Previous')}{numbers}{go(at + 1, 'Next')}"
        f"{go(last, 'Last')}{said}{_switch(pages.name, 'Show all')}",
    )


def _numbers(at: int, last: int) -> list[int | None]:
    """The pages with a button, at most 7 places. None stands for those between."""
    if last < 7:
        return list(range(last + 1))
    if at < 4:
        return [*range(5), None, last]
    if at > last - 4:
        return [0, None, *range(last - 4, last + 1)]
    return [0, None, at - 1, at, at + 1, None, last]
