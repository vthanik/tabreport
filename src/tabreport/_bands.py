"""The lines at the top and bottom of the paper, with ``{page}`` and others."""

from __future__ import annotations

import datetime as dt
import os
import sys
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any

from ._errors import InputError
from ._model import Band, Field, Look
from ._text import line

FIELDS: tuple[Field, ...] = ("page", "pages", "table_page", "table_pages")
NAMES = ("program", "program_path", "datetime")
_NOW: ContextVar[dt.datetime | None] = ContextVar("now", default=None)


@contextmanager
def one_time() -> Iterator[None]:
    """Inside of it ``{datetime}`` is the same in all tables and files."""
    token = _NOW.set(dt.datetime.now(dt.UTC))
    try:
        yield
    finally:
        _NOW.reset(token)


def as_band(sides: Mapping[str, Any], where: str) -> dict[str, tuple[str, ...]]:
    """The lines of each side that a step names."""
    out = {}
    for slot, text in sides.items():
        many = isinstance(text, Sequence) and not isinstance(text, str)
        out[slot] = tuple(text) if many else (text,)
        for one in out[slot]:
            if not isinstance(one, str):
                raise InputError(f"{where}: {slot}= takes text, not {one!r}.")
            line(one, f"{where}: {slot}=", dict.fromkeys(NAMES, ""), FIELDS)
    return out


def bands(
    said: Mapping[str, tuple[str, ...]], where: str, look: Look
) -> tuple[Band, ...]:
    """One band for each line, from the top. A shorter side ends earlier."""
    if not any(said.values()):
        return ()
    known = program()
    sides = {
        slot: [line(text, f"{where}()", known, FIELDS) for text in lines]
        for slot, lines in said.items()
    }
    count = max(len(lines) for lines in sides.values())
    every = (
        Band(**{s: v[i] for s, v in sides.items() if i < len(v)}, look=look)
        for i in range(count)
    )
    return tuple(band for band in every if band.slots)


def program() -> dict[str, str]:
    """The name of the program that runs, and the time. Footnotes know them too."""
    path = getattr(sys.modules.get("__main__"), "__file__", None)
    file = Path(path).resolve() if path else None
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    now = (
        dt.datetime.fromtimestamp(int(epoch), dt.UTC)
        if epoch
        else _NOW.get() or dt.datetime.now(dt.UTC)
    )
    # Not %b, which follows the language of the computer.
    month = "JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC"[now.month * 3 - 3 : now.month * 3]
    return {
        "program": file.name if file else "<interactive>",
        "program_path": str(file) if file else "<interactive>",
        "datetime": f"{now:%d}{month}{now:%Y %H:%M:%S}",
    }
