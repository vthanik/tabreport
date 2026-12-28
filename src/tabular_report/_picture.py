"""Pictures inside an HTML table: PNG, JPEG, and SVG drawn as PNG."""

from __future__ import annotations

import base64
import binascii
import re
from functools import lru_cache
from urllib.parse import unquote_to_bytes

from ._css import Css, Lose, Style, length
from ._model import Image

_DPI = 300
_SIDES = ("width", "height")


def inside(kind: str, data: str) -> bytes:
    """What a ``data:`` address holds. Nothing if it is damaged."""
    if not kind.endswith("base64"):
        return unquote_to_bytes(data)
    try:
        return base64.b64decode(unquote_to_bytes(data))
    except binascii.Error:
        return b""


def sized(css: Css, font: float, own: tuple[float, float]) -> tuple[float, float]:
    """Width and height in points. ``own`` is the size of the picture in pixels."""
    width, height = (
        None if value[-1:] == "%" else length(_pixels(value), font)
        for value in (css.get("width", ""), css.get("height", ""))
    )
    ratio = own[0] / own[1]
    if width and height:
        return width, height
    if height:
        return height * ratio, height
    width = width or own[0] * 0.75
    return width, width / ratio


def image_size(data: bytes) -> tuple[int, int] | None:
    """Width and height of a PNG or JPEG in pixels, from its first bytes."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) > 24:
        two = int.from_bytes(data[16:20]), int.from_bytes(data[20:24])
        return two if all(two) else None
    at = 2
    while data[:2] == b"\xff\xd8" and at + 9 < len(data) and data[at] == 0xFF:
        mark = data[at + 1]
        # The start of the picture, in all its kinds but tables (C4, C8, CC).
        if 0xC0 <= mark <= 0xCF and mark not in (0xC4, 0xC8, 0xCC):
            height = int.from_bytes(data[at + 5 : at + 7])
            width = int.from_bytes(data[at + 7 : at + 9])
            return (width, height) if width and height else None
        at += 2 + int.from_bytes(data[at + 2 : at + 4])
    return None


def _pixels(value: str) -> str:
    """A number without a unit, as in ``width="40"``, is in pixels."""
    return value + "px" if re.fullmatch(r"[\d.]+", value) else value


def drawn(svg: str, css: Css, style: Style, lose: Lose) -> Image | None:
    """An SVG drawing as a picture, 300 dots for each inch."""
    try:
        import resvg_py  # noqa: F401
    except ImportError:
        lose("a small chart or drawing (SVG). To keep it, install 'resvg-py'")
        return None
    start = re.search(r"(?is)<svg\b[^>]*>", svg)
    if start is None:
        lose("a drawing (SVG) that cannot be read")
        return None
    tag = start[0]
    box = re.search(r"""(?i)\bviewBox\s*=\s*["']([^"']*)""", tag)
    four = [float(n) for n in re.findall(r"-?[\d.]+", box[1])] if box else []
    sides = [re.search(rf"""(?i)\s{n}\s*=\s*["']([\d.]+)""", tag) for n in _SIDES]
    if not four and all(sides):
        four = [0.0, 0.0, *(float(side[1]) for side in sides if side)]
    own = (four[2], four[3]) if len(four) == 4 and min(four[2:]) > 0 else (300.0, 150.0)
    width, height = sized(css, style.size, own)
    name = re.search(r"""(?i)\baria-label\s*=\s*["']([^"']*)""", tag)
    # The size is ours now. ``currentColor`` is the colour of the text around it.
    tag = re.sub(r"""(?is)\s(width|height)\s*=\s*("[^"]*"|'[^']*')""", "", tag)
    tag = re.sub(r"(?i)(?<=[\"';\s])(width|height)\s*:[^;\"']*;?", "", tag)
    tag = (
        tag if "xmlns=" in tag else f'<svg xmlns="http://www.w3.org/2000/svg"{tag[4:]}'
    )
    tag = (
        f'{tag[:4]} width="{width * _DPI / 72:.2f}" height="{height * _DPI / 72:.2f}" '
        f'color="{style.color}"{tag[4:]}'
    )
    if not box:
        tag = f'{tag[:4]} viewBox="0 0 {width / 0.75:g} {height / 0.75:g}"{tag[4:]}'
    data = _png(tag + svg[start.end() :], style.fonts[0], style.size / 0.75)
    if data is None:
        lose("a drawing (SVG) that cannot be read")
        return None
    return Image(data, width, height, name[1] if name else "")


@lru_cache(maxsize=1024)
def _png(svg: str, font: str, size: float) -> bytes | None:
    import resvg_py

    # No other file is opened, whatever the drawing asks for.
    svg = re.sub(r"""(?is)\b(xlink:)?href\s*=\s*(["'])(?!#|data:).*?\2""", "", svg)
    try:
        return bytes(resvg_py.svg_to_bytes(svg, font_family=font, font_size=size))
    except ValueError:
        return None
