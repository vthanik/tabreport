"""Draws a matplotlib figure into a PDF as lines and letters, not as a picture.

It stays sharp at every size, its text can be searched and copied, and the file is
small. ReportLab cannot take in another PDF, so matplotlib draws right onto its page.
"""

from __future__ import annotations

import functools
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from matplotlib import font_manager
from matplotlib.backend_bases import RendererBase
from matplotlib.path import Path as Outline
from matplotlib.textpath import TextPath
from matplotlib.transforms import Affine2D
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFError, TTFont
from reportlab.pdfgen.canvas import Canvas

MOST = 40_000
"""With more shapes, a picture is smaller and opens faster."""
_CAPS = {"butt": 0, "round": 1, "projecting": 2}
_JOINS = {"miter": 0, "round": 1, "bevel": 2}


class TooMuch(Exception):  # noqa: N818
    """So many shapes that a picture is better."""


def draw(
    canvas: Canvas, figure: Any, x: float, y: float, width: float, height: float
) -> None:
    """The figure with its lower left corner at ``x, y``, in points."""
    wide, high = figure.get_size_inches()
    own = figure.dpi
    figure.dpi = 72
    try:
        count = _Count(wide * 72, high * 72)
        figure.draw(count)
        if count.shapes > MOST:
            raise TooMuch
        canvas.saveState()
        canvas.translate(x, y)
        canvas.scale(width / (wide * 72), height / (high * 72))
        figure.draw(_Renderer(canvas, wide * 72, high * 72))
        canvas.restoreState()
    finally:
        figure.dpi = own


class _Count(RendererBase):
    """Draws nothing and counts."""

    def __init__(self, width: float, height: float) -> None:
        super().__init__()
        self.width, self.height, self.shapes = width, height, 0

    def flipy(self) -> bool:
        return False

    def get_canvas_width_height(self) -> tuple[float, float]:
        return self.width, self.height

    def draw_path(
        self, gc: Any, path: Any, transform: Any, rgbFace: Any = None  # noqa: N803
    ) -> None:  # fmt: skip
        self.shapes += 1 + len(path.vertices) // 50

    def draw_image(self, gc: Any, x: float, y: float, im: Any, *more: Any) -> None:
        self.shapes += 1

    def draw_text(
        self, gc: Any, x: float, y: float, s: str, prop: Any, angle: float,
        ismath: Any = False, mtext: Any = None,
    ) -> None:  # fmt: skip
        self.shapes += 1


class _Renderer(_Count):
    def __init__(self, canvas: Canvas, width: float, height: float) -> None:
        super().__init__(width, height)
        self.canvas = canvas

    def draw_path(
        self, gc: Any, path: Any, transform: Any, rgbFace: Any = None  # noqa: N803
    ) -> None:  # fmt: skip
        canvas, line = self.canvas, gc.get_linewidth()
        red, green, blue, alpha = gc.get_rgb()
        stroke = line > 0 and alpha > 0
        face = None if rgbFace is None else tuple(rgbFace)
        canvas.saveState()
        self._clip(gc)
        shape = self._outline(path, transform)
        if face is not None:
            clear = face[3] if len(face) > 3 and not gc.get_forced_alpha() else None
            canvas.setFillColorRGB(*face[:3], alpha=gc.get_alpha()
                                   if clear is None else clear)  # fmt: skip
        if face is not None and gc.get_hatch():
            canvas.drawPath(shape, stroke=0, fill=1)
            self._hatch(gc, path, transform)
            face, shape = None, self._outline(path, transform)
        if stroke:
            canvas.setStrokeColorRGB(red, green, blue, alpha=alpha)
            canvas.setLineWidth(line)
            canvas.setLineCap(_CAPS[str(gc.get_capstyle())])
            canvas.setLineJoin(_JOINS[str(gc.get_joinstyle())])
            start, dashes = gc.get_dashes()
            if dashes is not None:
                canvas.setDash([float(v) for v in dashes], float(start or 0))
        if stroke or face is not None:
            canvas.drawPath(shape, stroke=int(stroke), fill=int(face is not None))
        canvas.restoreState()

    def _outline(self, path: Any, transform: Any) -> Any:
        out = self.canvas.beginPath()
        # Lines far outside the page are cut, because some readers fail with them.
        page = (0.0, 0.0, self.width, self.height)
        clip = page if not path.codes is not None and path.should_simplify else None
        last = (0.0, 0.0)
        for points, code in path.iter_segments(transform, clip=clip, curves=True):
            at = [float(v) for v in points]
            if code == Outline.MOVETO:
                out.moveTo(*at)
            elif code == Outline.LINETO:
                out.lineTo(*at)
            elif code == Outline.CURVE3:
                (a, b), (c, d, e, f) = last, at
                out.curveTo(a + 2 / 3 * (c - a), b + 2 / 3 * (d - b),
                            e + 2 / 3 * (c - e), f + 2 / 3 * (d - f), e, f)  # fmt: skip
            elif code == Outline.CURVE4:
                out.curveTo(*at)
            elif code == Outline.CLOSEPOLY:
                out.close()
                continue
            last = (at[-2], at[-1])
        return out

    def _clip(self, gc: Any) -> None:
        if (box := gc.get_clip_rectangle()) is not None:
            shape = self.canvas.beginPath()
            shape.rect(*map(float, box.bounds))
            self.canvas.clipPath(shape, stroke=0, fill=0)
        path, transform = gc.get_clip_path()
        if path is not None:
            self.canvas.clipPath(self._outline(path, transform), stroke=0, fill=0)

    def _hatch(self, gc: Any, path: Any, transform: Any) -> None:
        """The pattern in squares of one inch, cut at the edge of the shape."""
        canvas, ends = self.canvas, path.get_extents(transform)
        color = gc.get_hatch_color()
        canvas.saveState()
        canvas.clipPath(self._outline(path, transform), stroke=0, fill=0)
        canvas.setStrokeColorRGB(*color[:3])
        canvas.setFillColorRGB(*color[:3])
        canvas.setLineWidth(gc.get_hatch_linewidth())
        for i in range(int(ends.x0 // 72), int(ends.x1 // 72) + 1):
            for j in range(int(ends.y0 // 72), int(ends.y1 // 72) + 1):
                move = Affine2D().scale(72).translate(72 * i, 72 * j)
                shape = self._outline(gc.get_hatch_path(), move)
                canvas.drawPath(shape, stroke=1, fill=1)
        canvas.restoreState()

    def draw_image(self, gc: Any, x: float, y: float, im: Any, *more: Any) -> None:
        from PIL import Image

        canvas = self.canvas
        high, wide = im.shape[:2]
        canvas.saveState()
        self._clip(gc)
        turn: Sequence[float] = (wide, 0, 0, high, x, y)
        if more and more[0] is not None:
            turn = more[0].frozen().to_values()
            turn = (*turn[:4], turn[4] + x, turn[5] + y)
        canvas.transform(*map(float, turn))
        picture = ImageReader(Image.fromarray(im[::-1]))
        canvas.drawImage(picture, 0, 0, 1, 1, mask="auto")
        canvas.restoreState()

    def draw_text(
        self, gc: Any, x: float, y: float, s: str, prop: Any, angle: float,
        ismath: Any = False, mtext: Any = None,
    ) -> None:  # fmt: skip
        file = font_manager.fontManager.findfont(prop)
        name = None if ismath else _font(str(file), getattr(file, "face_index", 0))
        known = pdfmetrics.getFont(name).face.charToGlyph if name else {}
        if name is None or any(ord(char) not in known for char in s):
            # Formulas, and signs that another font has: their outlines are drawn.
            path = TextPath((0, 0), s if ismath else s.replace("$", r"\$"), prop=prop)
            place = Affine2D().rotate_deg(angle).translate(float(x), float(y))
            gc.set_linewidth(0)
            self.draw_path(gc, path, place, gc.get_rgb())
            return
        canvas = self.canvas
        red, green, blue, alpha = gc.get_rgb()
        canvas.saveState()
        self._clip(gc)
        canvas.setFillColorRGB(red, green, blue, alpha=alpha)
        canvas.translate(float(x), float(y))
        if angle:
            canvas.rotate(angle)
        canvas.setFont(name, prop.get_size_in_points())
        canvas.drawString(0, 0, s)
        canvas.restoreState()


@functools.cache
def _font(file: str, face: int) -> str | None:
    """The font in this file, ready for ReportLab. None if it cannot take it."""
    name = f"plot:{Path(file).stem}:{face}"
    try:
        font = TTFont(name, file, subfontIndex=face)
    except (TTFError, OSError):
        return None
    # The page can have the same font with other widths of its digits, and a PDF takes
    # each name only once.
    font.face.name += b"-Figure"
    pdfmetrics._fonts[name] = font
    return name
