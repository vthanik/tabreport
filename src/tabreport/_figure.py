"""Plots and pictures, which stand on a page as a table does."""

from __future__ import annotations

import functools
import io
import math
import os
import pickle
import re
import sys
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, fields, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from ._bands import program
from ._errors import InputError
from ._measure import basic, em, generic
from ._model import Align, Cell, Image, Line, Look, Page, Piece, Row, Table
from ._picture import image_size
from ._resolve import frame
from ._settings import Settings
from ._text import line
from ._words import as_width, one_of, text

LETTERS = 6.5
"""A figure that shares its page gets no smaller than these letters, in points."""
_PICTURE = 2 / 3
"""How small a picture gets whose letters we cannot measure."""


@dataclass(frozen=True, slots=True)
class Figure:
    """A plot or a picture. A plot is drawn only when a file is made."""

    plot: Any
    """A PNG or JPEG file as bytes, or a plot."""
    width: float | None = None
    height: float | None = None
    align: Align = "center"
    dpi: float = 300
    alt: str | None = None
    source: Any = None
    """The object of another package that the plot came from."""

    @property
    def frame(self) -> Any:
        """The numbers behind the plot, if the object has them."""
        return getattr(self.source, "frame", None)

    @property
    def values(self) -> Mapping[str, str]:
        """What a title can name in braces, if a drawing says it: ``{"sex": "F"}``."""
        return getattr(self.plot, "values", {}) if _is_drawing(self.plot) else {}

    def __reduce__(self) -> tuple[Any, ...]:
        """For ``pickle``. A plot that it cannot store becomes a picture."""
        plot = self.plot
        if not _can_be_stored(plot):
            plot = _drawn(plot, *_shape(plot), self.dpi)
        source = None if self.frame is None else SimpleNamespace(frame=self.frame)
        own = {one.name: getattr(self, one.name) for one in fields(self)}
        return _again, (own | {"plot": plot, "source": source},)


def sized(figure: Figure, said: Mapping[str, Any]) -> Figure:
    """The figure with ``width=``, ``height=``, ``align=`` and ``alt=``."""
    own = dict(said)
    for name in ("width", "height"):
        if name in own:
            inches = as_width(own[name], f"Report(): {name}=")
            if isinstance(inches, str):
                raise InputError(
                    f"Report(): {name}={own[name]!r} of a picture is in inches, or "
                    "text such as '89mm'."
                )
            own[name] = inches
    if "align" in own:
        one_of("left", "center", "right")(own["align"], "Report(): align=")
    if "alt" in own:
        text(own["alt"], "Report(): alt=")
    return replace(figure, **own)


def titled(figure: Figure, titles: tuple[str, ...]) -> Figure:
    """A drawing can leave out what the titles say already."""
    plot = figure.plot
    if not (_is_drawing(plot) and hasattr(type(plot), "titled")):
        return figure
    return replace(figure, plot=plot.titled(titles))


def texts(figure: Figure) -> Iterator[str]:
    """The words in a matplotlib figure. Of other plots nobody knows them."""
    if hasattr(figure.plot, "findobj"):
        from matplotlib.text import Text

        yield from (one.get_text() for one in figure.plot.findobj(Text))


def _again(parts: dict[str, Any]) -> Figure:
    return Figure(**parts)


def _can_be_stored(plot: Any) -> bool:
    try:
        pickle.dumps(plot)
    except Exception:  # Each kind of object has its own error for it.
        return False
    return True


def is_plot(plot: Any) -> bool:
    try:
        return as_plot(plot) is not None
    except InputError:
        return False


def as_plot(plot: Any) -> Any:
    if isinstance(plot, str | os.PathLike):
        path = Path(plot).expanduser()
        try:
            data = path.read_bytes()
        except OSError as error:
            why = error.strerror or error
            raise InputError(f"Report(): cannot read {str(path)!r}: {why}.") from error
        return _as_picture(data, repr(path.name))
    if isinstance(plot, bytes | bytearray):
        return _as_picture(bytes(plot), "the picture")
    if _is_plotnine(plot) or _is_drawing(plot):
        return plot
    # The parts of a matplotlib figure, and the grids of seaborn, know their figure.
    module = sys.modules.get("matplotlib.figure")
    for one in (plot, getattr(plot, "figure", None)):
        if module is not None and isinstance(one, module.Figure):
            return one
    raise InputError(
        f"Report() cannot read {type(plot).__name__!r}. It takes a data frame of "
        "pandas, Polars or PyArrow, a list of dictionaries, a great_tables table, a "
        "matplotlib or plotnine figure, the name or the bytes of a PNG or JPEG file, "
        "or a list of these."
    )


def _as_picture(data: bytes, name: str) -> bytes:
    if image_size(data) is None:
        raise InputError(f"Report(): {name} is not a PNG or JPEG file.")
    return data


def _is_drawing(plot: Any) -> bool:
    """A `Drawing` of another package, which draws itself in the size it gets."""
    return all(hasattr(type(plot), name) for name in ("fit", "least", "draw"))


def _is_plotnine(plot: Any) -> bool:
    # A plot of a package cannot exist before the package is loaded.
    package = sys.modules.get("plotnine")
    several = sys.modules.get("plotnine.composition")
    return (package is not None and isinstance(plot, package.ggplot)) or (
        several is not None and isinstance(plot, several.Compose)
    )


def lay_out(figure: Figure, says: Settings) -> Table:
    """A finished table with the plot as its only cell."""
    known = figure.values
    titles = [line(text, "title()", known) for text in says.titles]
    below = (*says.notes, *says.last_notes, *says.theme_notes)
    notes = [line(text, "add_footnote()", program() | dict(known)) for text in below]
    around = frame(says, titles, notes)
    if says.title_below:
        around = replace(around, titles=(), notes=(*around.titles, *around.notes))
    wide, high = room(around)
    if high < 36:
        raise InputError(
            "The titles and footnotes leave no room for the figure. Use smaller "
            "margins, a smaller font or fewer lines."
        )
    alt = figure.alt
    if alt is None:
        alt = " ".join("".join(p.text for p in text) for text in titles)
    size = most(figure, wide / 72, high / 72)
    image = picture(figure, size, size, alt)
    return replace(around, widths=(wide / 72,), body=(cell(figure, image, high),))


def cell(figure: Figure, image: Image, high: float) -> Row:
    """The row that holds the plot at its top, ``high`` points high."""
    look = Look(
        align=figure.align,
        valign="top",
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


def picture(figure: Figure, size: Size, canvas: Size, alt: str) -> Image:
    """The plot drawn on ``canvas``, and printed in this size."""
    part, plot = size[0] / canvas[0], figure.plot
    try:
        data = _drawn(plot, *canvas, figure.dpi * part)
    except Exception as error:
        raise InputError(f"The plot cannot be drawn: {error}") from error
    lines = None if isinstance(plot, bytes) else functools.partial(_with, plot, *canvas)
    return Image(data, size[0] * 72, size[1] * 72, alt, lines)


def most(figure: Figure, wide: float, high: float) -> Size:
    """The size in this room. A size that is said stays, or is an error."""
    return _size(figure, figure.plot, wide, high)


def canvas(figure: Figure, size: Size) -> Size:
    """How large the plot is drawn, if ``size`` is the most it can have.

    It is not drawn smaller than it was made: there its letters would run into each
    other. So it gets smaller as a picture does, with all that is in it.
    """
    plot = figure.plot
    if isinstance(plot, bytes) or _is_drawing(plot) or figure.width or figure.height:
        return size
    own = _shape(plot)
    return own if own[0] < size[0] else size


def draws_itself(figure: Figure | None) -> bool:
    return figure is not None and _is_drawing(figure.plot)


def least(figure: Figure, size: Size, width: float | None = None) -> Size:
    """The smallest size in which the letters can still be read.

    A drawing with a ``width`` keeps it, and gets only lower.
    """
    if figure.width or figure.height:
        return size
    if _is_drawing(figure.plot):
        wide, high = figure.plot.least(width and min(width, size[0]))
        return min(wide, size[0]), min(high, size[1])
    width, height = canvas(figure, size)
    letters = _letters(figure.plot)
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
        raise InputError(f"The plot cannot be drawn: {error}") from error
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
    row, gaps = _line_height(page.font, page.font_size), around.gaps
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


def _line_height(font: str, size: float) -> float:
    """A line of text in Word, in points: whole twentieths, as a file counts them."""
    return round(size * max(_from_file(font), _of_ours(font)) * 20) / 20


def _of_ours(font: str) -> float:
    """Our three fonts need this much. An RTF file has one of them in every case."""
    return 1.1328 if basic(font) == "Courier New" else 1.1499


def _from_file(font: str) -> float:
    """What another font needs: 1.215 for Verdana. Word takes it from the same table."""
    from ._formats.pdf_fonts import face, installed

    if generic(font):
        return 0.0
    if not installed(font):
        return 1.33  # nobody knows: as Segoe UI, the highest of the usual fonts
    its = face(font, False, False)
    return its.above + its.below + its.gap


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
            if used and used + more > room:
                used, count = wide(word), count + 1
            else:
                used += more
    return count * _line_height(look.font or page.font, size)


def _size(figure: Figure, plot: Any, wide: float, high: float) -> tuple[float, float]:
    """Width and height in inches. What is not said follows from the shape."""
    width, height = figure.width, figure.height
    shape = _shape(plot, width or wide, height or high)
    if _is_drawing(plot) and height is None and width is None:
        width, height = shape
    ratio = shape[0] / shape[1]
    if width is None and height is None:
        width = min(wide, high * ratio)
    if width is None:
        assert height is not None
        width = height * ratio
    if height is None:
        height = width / ratio
    if width > wide + 0.005 or height > high + 0.005:
        raise InputError(
            f"Report(): a picture of {width:.2f} x {height:.2f} in does not fit. This "
            f"page has room for {wide:.2f} x {high:.2f} in. Without width= and "
            "height=, the plot is made as large as fits."
        )
    return width, height


def _shape(plot: Any, wide: float = 9.0, high: float = 6.0) -> tuple[float, float]:
    """Width and height in any unit. ``wide`` and ``high``: the room in inches."""
    if _is_drawing(plot):
        width, height = plot.fit(wide, high)
        return float(width), float(height)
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

    # Notebooks cut the empty edges off, and the size would not be the one asked.
    with rc_context({"savefig.bbox": None}):
        _with(plot, width, height, lambda one: one.savefig(out, format="png", dpi=dpi))
    return out.getvalue()


def _with(plot: Any, width: float, height: float, use: Callable[[Any], None]) -> None:
    """Call ``use`` with the plot as a matplotlib figure of this size."""
    if _is_drawing(plot):
        use(plot.draw(width, height))
        return
    if _is_plotnine(plot):
        theme: Any = sys.modules["plotnine"].theme
        made = (plot + theme(figure_size=(width, height))).draw()
        try:
            use(made)
        finally:
            sys.modules["matplotlib.pyplot"].close(made)
        return
    own = tuple(plot.get_size_inches())
    plot.set_size_inches(width, height, forward=False)
    try:
        use(plot)
    finally:
        plot.set_size_inches(own, forward=False)


def close(figure: Figure) -> None:
    """Else a notebook shows a matplotlib figure once more below the cell."""
    pyplot = sys.modules.get("matplotlib.pyplot")
    if pyplot is not None:
        plot = figure.plot
        if not (isinstance(plot, bytes) or _is_plotnine(plot) or _is_drawing(plot)):
            pyplot.close(plot)
