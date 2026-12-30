"""Plots and pictures, which stand on a page as a table does."""

from __future__ import annotations

import io
import math
import os
import pickle
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from ._errors import InputError
from ._formats import row_height
from ._measure import em
from ._model import Align, Cell, Image, Line, Look, Page, Piece, Row, Table, VAlign
from ._picture import image_size
from ._resolve import frame
from ._settings import Settings
from ._text import line

LETTERS = 6.5
"""A figure that shares its page gets no smaller than these letters, in points."""
_PICTURE = 2 / 3
"""How small a picture gets whose letters we cannot measure."""


@dataclass(frozen=True, slots=True)
class Figure:
    """What ``figure()`` was told. A plot is drawn only when a file is made."""

    plots: tuple[Any, ...]
    """Each is a PNG or JPEG file as bytes, or a plot."""
    width: float | None = None
    height: float | None = None
    align: Align = "center"
    valign: VAlign = "middle"
    dpi: float = 300
    alt: str | None = None
    source: Any = None
    """The result of another package that the plot came from."""
    said: tuple[Mapping[str, Any], ...] = ()
    """What each plot of a list says about itself: titles, footnotes and alt."""

    @property
    def frame(self) -> Any:
        """The numbers behind the plot, if the result has them."""
        return getattr(self.source, "frame", None)

    def __reduce__(self) -> tuple[Any, ...]:
        """For ``pickle``. A plot that it cannot store becomes a picture."""
        plots = tuple(
            p if _can_be_stored(p) else _drawn(p, *_shape(p), self.dpi)
            for p in self.plots
        )
        source = None if self.frame is None else SimpleNamespace(frame=self.frame)
        own = {one.name: getattr(self, one.name) for one in fields(self)}
        return _again, (own | {"plots": plots, "source": source},)


def _again(parts: dict[str, Any]) -> Figure:
    return Figure(**parts)


def _can_be_stored(plot: Any) -> bool:
    try:
        pickle.dumps(plot)
    except Exception:  # Each kind of object has its own error for it.
        return False
    return True


def as_plots(plot: Any) -> tuple[Any, ...]:
    many = plot if isinstance(plot, list | tuple) else [plot]
    if not many:
        raise InputError("figure(): the list of plots is empty.")
    return tuple(map(_as_plot, many))


def is_plot(plot: Any) -> bool:
    try:
        return bool(as_plots(plot))
    except InputError:
        return False


def _as_plot(plot: Any) -> Any:
    if isinstance(plot, str | os.PathLike):
        path = Path(plot).expanduser()
        try:
            data = path.read_bytes()
        except OSError as error:
            why = error.strerror or error
            raise InputError(f"figure(): cannot read {str(path)!r}: {why}.") from error
        return _as_picture(data, repr(path.name))
    if isinstance(plot, bytes | bytearray):
        return _as_picture(bytes(plot), "the picture")
    if _is_plotnine(plot):
        return plot
    # The parts of a matplotlib figure, and the grids of seaborn, know their figure.
    module = sys.modules.get("matplotlib.figure")
    for one in (plot, getattr(plot, "figure", None)):
        if module is not None and isinstance(one, module.Figure):
            return one
    raise InputError(
        "figure() needs a matplotlib figure, a plotnine plot, or a PNG or JPEG file, "
        f"not {type(plot).__name__!r}. For another kind of plot, give the bytes of a "
        "PNG file."
    )


def _as_picture(data: bytes, name: str) -> bytes:
    if image_size(data) is None:
        raise InputError(f"figure(): {name} is not a PNG or JPEG file.")
    return data


def _is_plotnine(plot: Any) -> bool:
    # A plot of a package cannot exist before the package is loaded.
    package = sys.modules.get("plotnine")
    several = sys.modules.get("plotnine.composition")
    return (package is not None and isinstance(plot, package.ggplot)) or (
        several is not None and isinstance(plot, several.Compose)
    )


def lay_out(figure: Figure, says: Settings) -> tuple[Table, ...]:
    """One finished table for each plot, with the plot as its only cell."""
    out = []
    for number, plot in enumerate(figure.plots, 1):
        said = figure.said[number - 1] if figure.said else {}
        own = says.titles or said.get("titles", ())
        titles = [line(text, "The title") for text in own]
        own = (
            *says.first_notes, *said.get("footnotes", ()), *says.notes,
            *said.get("last_footnotes", ()), *says.last_notes,
        )  # fmt: skip
        around = frame(says, titles, [line(text, "The footnote") for text in own])
        wide, high = room(around)
        if high < 36:
            raise InputError(
                "The titles and footnotes leave no room for the figure. Use smaller "
                "margins, a smaller font or fewer lines."
            )
        alt = said.get("alt") if figure.alt is None else figure.alt
        if alt is None:
            alt = " ".join("".join(p.text for p in text) for text in titles)
        size = _size(figure, _shape(plot), wide / 72, high / 72)
        image = picture(figure, size, size, alt, number)
        out.append(
            replace(around, widths=(wide / 72,), body=(cell(figure, image, high),))
        )
    return tuple(out)


def cell(figure: Figure, image: Image, high: float) -> Row:
    """The row that holds the plot, ``high`` points high."""
    look = Look(
        align=figure.align,
        valign=figure.valign,
        pad_top=0,
        pad_bottom=0,
        pad_left=0,
        pad_right=0,
    )
    return Row((Cell((Piece("", image=image),), look),), "figure", height=high)


def as_high_as_needed(table: Table) -> Table:
    """A plot in another document does not take a page of its own."""
    rows = []
    for row in table.body:
        image = row.cells[0].text[0].image if row.kind == "figure" else None
        rows.append(replace(row, height=image.height) if image else row)
    return replace(table, body=tuple(rows))


Size = tuple[float, float]
"""Width and height in inches."""


def picture(
    figure: Figure, size: Size, canvas: Size, alt: str, number: int = 1
) -> Image:
    """The plot drawn on ``canvas``, and printed in this size."""
    part = size[0] / canvas[0]
    try:
        data = _drawn(figure.plots[number - 1], *canvas, figure.dpi * part)
    except Exception as error:
        which = f"plot {number}" if len(figure.plots) > 1 else "the plot"
        raise InputError(f"figure(): {which} cannot be drawn: {error}") from error
    return Image(data, size[0] * 72, size[1] * 72, alt)


def most(figure: Figure, wide: float, high: float) -> Size:
    """The size in this room. A size that is said stays, or is an error."""
    return _size(figure, _shape(figure.plots[0]), wide, high)


def canvas(figure: Figure, size: Size) -> Size:
    """How large the plot is drawn, if ``size`` is the most it can have.

    It is not drawn smaller than it was made: there its letters would run into each
    other. So it gets smaller as a picture does, with all that is in it.
    """
    plot = figure.plots[0]
    if isinstance(plot, bytes) or figure.width or figure.height:
        return size
    own = _shape(plot)
    return own if own[0] < size[0] else size


def least(figure: Figure, size: Size) -> Size:
    """The smallest size in which the letters can still be read."""
    if figure.width or figure.height:
        return size
    width, height = canvas(figure, size)
    letters = _letters(figure.plots[0])
    part = _PICTURE if letters is None else min(1.0, LETTERS / letters)
    return width * part, height * part


def _letters(plot: Any) -> float | None:
    """The smallest letters of a plot in points. None if we cannot know it."""
    if isinstance(plot, bytes):
        return None
    from matplotlib.text import Text

    try:
        made = plot.draw() if _is_plotnine(plot) else plot
        made.draw_without_rendering()  # Only then has an axis its numbers.
    except Exception as error:
        raise InputError(f"figure(): the plot cannot be drawn: {error}") from error
    sizes = [
        float(text.get_fontsize())
        for text in made.findobj(Text)
        if text.get_visible() and text.get_text().strip()
    ]
    if made is not plot:
        sys.modules["matplotlib.pyplot"].close(made)
    return min(sizes, default=None)


def room(around: Table) -> tuple[float, float]:
    """Width and height in points that titles, notes and page lines leave free.

    Counted as in R, so that a figure has the same size in every kind of file.
    """
    page = around.page
    top, right, bottom, left = (m / 20 for m in page.margin_twips)
    wide, high = (t / 20 for t in page.twips)
    wide, high = wide - left - right, high - top - bottom
    row, gaps = row_height(page.font_size), around.gaps
    empty = 1  # Word wants a line after a table.
    for lines, more in (
        (around.titles, gaps.title_above + gaps.title_below),
        (around.notes, gaps.notes_above),
    ):
        if lines:
            empty += more
            empty += lines[0].look.border_top is not None
            empty += lines[-1].look.border_bottom is not None
    empty += len(around.page_footer)
    if count := len(around.page_header):
        # The page header stands in the margin. What does not fit there is lost.
        head = 1.4 * page.font_size * count
        empty += math.ceil(max(0.0, max(18.0, top - head) + head - top) / row)
    text = sum(_height(one, page, wide) for one in (*around.titles, *around.notes))
    return wide, high - empty * row - text


def _height(one: Line, page: Page, room: float) -> float:
    """Height of a line, which can need more than one line on the paper."""
    look = one.look
    size = look.size or page.font_size

    def wide(text: str) -> float:
        width = em(text, look.font or page.font, bool(look.bold), bool(look.italic))
        return width * size / 1000

    count = 0
    for part in "".join(piece.text for piece in one.text).split("\n"):
        used, count = 0.0, count + 1
        for word in re.findall(r"\S+", part):
            more = wide(word) + (wide(" ") if used else 0.0)
            if used and used + more > room - (look.hang if count > 1 else 0.0):
                used, count = wide(word), count + 1
            else:
                used += more
    return count * row_height(size)


def _size(
    figure: Figure, shape: tuple[float, float], wide: float, high: float
) -> tuple[float, float]:
    """Width and height in inches. What is not said follows from the shape."""
    ratio = shape[0] / shape[1]
    width, height = figure.width, figure.height
    if width is None and height is None:
        width = min(wide, high * ratio)
    if width is None:
        assert height is not None
        width = height * ratio
    if height is None:
        height = width / ratio
    if width > wide + 0.005 or height > high + 0.005:
        raise InputError(
            f"figure(): a plot of {width:.2f} x {height:.2f} in does not fit. This "
            f"page has room for {wide:.2f} x {high:.2f} in. Without width= and "
            "height=, the plot is made as large as fits."
        )
    return width, height


def _shape(plot: Any) -> tuple[float, float]:
    """Width and height in any unit."""
    if isinstance(plot, bytes):
        size = image_size(plot)
        assert size is not None
        return size
    if _is_plotnine(plot):
        while hasattr(plot, "last_plot"):  # Several plots have the size of the last.
            plot = plot.last_plot
        width, height = plot.theme.getp("figure_size")
    else:
        width, height = plot.get_size_inches()
    return float(width), float(height)


def _drawn(plot: Any, width: float, height: float, dpi: float) -> bytes:
    """The plot as a PNG file. A picture stays as it is."""
    if isinstance(plot, bytes):
        return plot
    out = io.BytesIO()
    if _is_plotnine(plot):
        theme: Any = sys.modules["plotnine"].theme
        sized = plot + theme(figure_size=(width, height), dpi=dpi)
        sized.save(out, format="png", dpi=dpi, verbose=False, limitsize=False)
        return out.getvalue()
    from matplotlib import rc_context

    own = tuple(plot.get_size_inches())
    plot.set_size_inches(width, height, forward=False)
    try:
        # Notebooks cut the empty edges off, and the size would not be the one asked.
        with rc_context({"savefig.bbox": None}):
            plot.savefig(out, format="png", dpi=dpi)
    finally:
        plot.set_size_inches(own, forward=False)
    return out.getvalue()


def close(figure: Figure) -> None:
    """Else a notebook shows a matplotlib figure once more below the cell."""
    pyplot = sys.modules.get("matplotlib.pyplot")
    if pyplot is not None:
        for plot in figure.plots:
            if not isinstance(plot, bytes) and not _is_plotnine(plot):
                pyplot.close(plot)


def checked(value: Any, name: str) -> None:
    good = isinstance(value, int | float) and not isinstance(value, bool)
    if not good or not (0 < value < math.inf):
        raise InputError(f"figure(): {name}= must be a number above 0.")


def one_of(value: Any, allowed: Sequence[str], name: str) -> None:
    if value not in allowed:
        raise InputError(
            f"figure(): {name}= must be one of {tuple(allowed)}, not {value!r}."
        )
