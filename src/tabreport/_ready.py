"""A report whose steps are worked out, and its pages for a file or a screen."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import chain
from typing import Any

import narwhals as nw

from . import _figure, _one_page, _values
from ._conditions import Stats
from ._errors import InputError
from ._frame import Frame
from ._great_tables import Styled, lay_out
from ._measure import basic, generic
from ._model import Page, Table
from ._resolve import notes_below, resolve
from ._settings import Leaf, Path, Settings, Spanner

LONGEST = 100.0
"""Inches of a picture. More is a file that few programs open."""


@dataclass(frozen=True, slots=True)
class Ready:
    """One table, one figure, or one page with several of them."""

    says: Settings
    data: Frame | None = None
    styled: Styled | None = None
    figure: _figure.Figure | None = None
    parts: tuple[tuple[Ready, ...], ...] = ()
    numbers: tuple[Mapping[str, Stats], ...] | None = None
    """For each row of the data, the numbers behind its cells, by column."""
    unused: tuple[str, ...] = ()
    """Columns of the data that are not printed and have no other use."""

    @property
    def every(self) -> list[Ready]:
        """This one and the parts of its page."""
        return [self, *chain(*self.parts)]

    def tables(
        self, says: Settings, known: dict[str, str], fitted: bool
    ) -> tuple[Table, ...]:
        """This table as a part of a page. ``known`` holds the marks of the others."""
        if self.styled is not None:
            return lay_out(self.styled, says, screen=not fitted)
        assert self.data is not None
        return resolve(self.data, says, fitted=fitted, known=known, divides=False)

    # ---- for a file ---------------------------------------------------------

    def pages(self, says: Settings | None = None, grows: bool = False) -> list[Table]:
        """The tables that start on a page. ``grows``: one can be wider than that."""
        says = says or self.says
        tables: Sequence[Table]
        if self.parts:
            tables = (_one_page.lay_out(self.parts, says),)
        elif self.figure is not None:
            tables = (_figure.lay_out(self.figure, says),)
        elif self.styled is not None:
            tables = lay_out(self.styled, says)
        else:
            assert self.data is not None
            tables = resolve(self.data, says, grows=grows)
        if says.footnote_place == "table":
            tables = tuple(map(notes_below, tables))
        if says.empty_place == "middle" and not grows:
            from ._formats.pdf_layout import filled

            tables = [
                filled(t) if t.body and t.body[0].kind == "nothing" else t
                for t in tables
            ]
        return list(tables)

    def picture(self) -> list[Table]:
        """For a picture: the text of the files, and nothing of the page."""
        says = replace(
            self.says, page_header={}, page_footer={}, footnote_place="table"
        )
        if self.figure is None and not self.parts:
            paper = says.page.twips[0] / 1440, LONGEST
            says = replace(says, page=replace(says.page, paper=paper))
        tables = self.pages(says, grows=True)
        return [_figure.as_high_as_needed(_wide_paper(one)) for one in tables]

    def sheets(self) -> list[Table]:
        """For Excel: one table for each sheet, without pages.

        Each part of a page is a sheet, with the titles and notes of the page.
        """
        says = replace(self.says, panels=(), footnote_place="page")
        if not self.parts:
            return replace(self, says=says).pages(grows=True)
        whole = _one_page.lay_out(self.parts, says, endless=True)
        return [
            replace(
                part,
                page=whole.page,
                page_header=whole.page_header,
                page_footer=whole.page_footer,
                titles=(*whole.titles, *part.titles),
                notes=(*part.notes, *whole.notes),
            )
            for part in whole.every[1:]
        ]

    # ---- for a screen -------------------------------------------------------

    def whole(
        self, fitted: bool = True, drawn: bool = True, paper: bool = False
    ) -> tuple[Table, ...]:
        """The table for a screen, without pages.

        Without ``fitted`` a column has no width, as in Markdown. Without ``drawn``, the
        plots of a page with several parts are only named. ``paper`` is for Quarto,
        which can make a PDF of it: the text of the files.
        """
        says = self.says
        if not paper:
            says = replace(says, page=says.page.on_screen)
        if self.parts:
            return (_one_page.lay_out(self.parts, says, fitted, drawn, not paper),)
        if self.figure is not None:
            return (_figure.lay_out(self.figure, says),)
        if self.styled is not None:
            return lay_out(self.styled, says, screen=True)
        assert self.data is not None
        if not fitted:
            says = replace(says, panels=())
        return resolve(self.data, says, fitted=fitted, grows=not paper, divides=False)

    def all_wide(self) -> Ready:
        """In the font whose letters are all equally wide, for a text."""
        page = replace(self.says.page, font="Courier New", screen_font=None)
        return replace(self, says=replace(self.says, page=page))

    # ---- fonts --------------------------------------------------------------

    @property
    def other_fonts(self) -> list[str]:
        """The fonts besides Arial, Times New Roman and Courier New."""
        fonts = [part.says.page.font for part in self.every]
        return [font for font in dict.fromkeys(fonts) if not generic(font)]

    def with_basic_fonts(self) -> Ready:
        """For RTF: with the closest of three fonts, and laid out for them."""
        says = self.says
        page = replace(says.page, font=basic(says.page.font))
        parts = tuple(
            tuple(part.with_basic_fonts() for part in row) for row in self.parts
        )
        return replace(
            self, says=replace(says, page=page, basic_fonts=True), parts=parts
        )

    # ---- values -------------------------------------------------------------

    @property
    def frame(self) -> Any:
        """The printed values as a data frame of text."""
        if self.figure is not None:
            if self.figure.frame is None:
                raise InputError(
                    "A figure has no printed values, so there is no data to give."
                )
            return self.figure.frame
        if self.parts:
            raise InputError(
                "This page has several parts. Use .frame of each table, or save them "
                "all: .save('page.pdf', data=True)."
            )
        if self.styled is not None:
            values = _values.of_html(self.styled.table)
            return _values.as_frame(values, self.styled.library)
        assert self.data is not None
        # Also a page that the title names, because nobody sees the title here.
        leaves = tuple(replace(one, label=one.whole) for one in self.says.leaves)
        says = replace(
            self.says, marked=(), panels=(), leaves=leaves, empty_headed=True
        )
        values = _values.of_tables(resolve(self.data, says, False, False))
        if not any(leaf.rows for leaf in says.leaves):
            values = replace(values, rows=[])  # Else the words that say so.
        return _values.as_frame(values, nw.get_native_namespace(self.data.frame))

    @property
    def all_numbers(self) -> Any:
        """The numbers behind the printed cells: a data frame with a row for each."""
        assert self.data is not None and self.numbers is not None
        says = self.says
        texts, labels = says.texts, dict(says.columns)
        over = _over(says.spanners)
        out: list[dict[str, Any]] = []
        for leaf in says.leaves:
            for i in leaf.rows:
                place = {**leaf.values, **{n: texts[n][i] for n in says.groups}}
                for name, stats in self.numbers[i].items():
                    if name not in labels:
                        continue
                    column = " | ".join((*over.get(name, ()), labels[name] or name))
                    out += [
                        place
                        | {"row": texts[says.host][i].strip(), "column": column}
                        | {"statistic": statistic, "value": value}
                        for statistic, value in stats.items()
                    ]
        names = [*says.leaves[0].values, *says.groups]
        names += ["row", "column", "statistic", "value"]
        columns = {name: [one[name] for one in out] for name in names}
        library = nw.get_native_namespace(self.data.frame)
        return nw.from_dict(columns, backend=library).to_native()

    def only(self, wanted: Mapping[str, str]) -> Ready:
        """The pages with these values of the page columns."""

        def fits(leaf: Leaf) -> bool:
            return all(leaf.values.get(name) == v for name, v in wanted.items())

        leaves = self.says.leaves
        at = [i for i, leaf in enumerate(leaves) if fits(leaf)]
        return replace(self, says=self.says.on_pages(at))

    def on_page(self, page: Page) -> Ready:
        return replace(self, says=replace(self.says, page=page))


def _over(spanners: Sequence[Spanner | str], path: Path = ()) -> dict[str, Path]:
    """The headings above each column, from the top."""
    out: dict[str, Path] = {}
    for one in spanners:
        out |= {one: path} if isinstance(one, str) else _over(one.parts, one.path)
    return out


def _wide_paper(table: Table) -> Table:
    """A picture ends where the table ends, so its paper can be as wide as that."""
    page, need = table.page, sum(table.widths)
    if need <= page.available:
        return table
    wide, high = (size / 1440 for size in page.twips)
    paper = wide + need - page.available, high
    return replace(table, page=replace(page, paper=paper))
