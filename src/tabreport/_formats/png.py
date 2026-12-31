"""A table as a picture, from our own PDF."""

from __future__ import annotations

import io
from collections.abc import Sequence
from typing import Any

from PIL import Image, ImageChops

from .._errors import InputError
from .._model import Table
from .pdf import render as pdf

LONGEST = 30000
"""Pixels. A longer or wider picture is a file that few programs open."""


def render(tables: Sequence[Table], dpi: float) -> bytes:
    """The pages below each other, each without the white paper around it."""
    try:
        import pypdfium2
    except ImportError as error:
        raise InputError(
            "A picture of a table needs the package pypdfium2: pip install pypdfium2."
        ) from error
    document = pypdfium2.PdfDocument(pdf(tables))
    try:
        pages = [
            _drawn(page, dpi)
            for page in (document[i] for i in range(min(len(document), 200)))
        ]
        more = len(document) > len(pages)
    finally:
        document.close()
    gap = round(dpi / 10)
    size = max(p.width for p in pages), sum(p.height + gap for p in pages) + gap
    if size[0] > LONGEST:
        raise InputError(
            "The table is too wide for a picture. Take fewer dots per inch, dpi=150, "
            "or show fewer columns."
        )
    if more or size[1] > LONGEST:
        raise InputError(
            "The table is too long for a picture. Save it as a .pdf file, or show "
            "fewer rows."
        )
    whole = Image.new("RGB", (size[0] + 2 * gap, size[1]), "white")
    top = gap
    for page in pages:
        whole.paste(page, (gap, top))
        top += page.height + gap
    out = io.BytesIO()
    whole.save(out, "PNG", dpi=(dpi, dpi), optimize=True)
    return out.getvalue()


def _drawn(page: Any, dpi: float) -> Image.Image:
    """The page without its white edges.

    A small picture finds them first: a whole page of this length has 400 MB.
    """
    width, height = page.get_size()
    small = page.render(scale=0.25).to_pil()
    left, top, right, bottom = _ink(small) or (0, 0, 1, 1)
    edges = (
        max(0, 4 * left - 8),
        max(0, height - 4 * bottom - 8),
        max(0, width - 4 * right - 8),
        max(0, 4 * top - 8),
    )
    image: Image.Image = page.render(scale=dpi / 72, crop=edges).to_pil()
    image = image.convert("RGB")
    return image.crop(_ink(image))


def _ink(image: Image.Image) -> tuple[int, int, int, int] | None:
    image = image.convert("RGB")
    white = Image.new("RGB", image.size, "white")
    return ImageChops.difference(image, white).getbbox()
