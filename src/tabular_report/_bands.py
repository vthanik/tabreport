"""The lines at the top and bottom of the paper, with ``{page}`` and others."""

from __future__ import annotations

import datetime as dt
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from ._errors import InputError
from ._model import Band, Field, Look
from ._text import line

SLOTS = ("left", "center", "right")
FIELDS: tuple[Field, ...] = ("page", "npages")
NAMES = ("program", "program_path", "datetime")


def as_band(
    value: Any, old: Mapping[str, tuple[str, ...]], where: str
) -> Mapping[str, tuple[str, ...]]:
    """What ``page_header=`` says, laid on what an earlier step said."""
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise InputError(
            f"page(): {where}= needs a dictionary: {{'right': 'Page {{page}}'}}."
        )
    out = dict(old)
    for slot, text in value.items():
        if slot not in SLOTS:
            raise InputError(f"page(): {where}= has no {slot!r}. Known are {SLOTS}.")
        lines = [] if text is None else [text]
        if isinstance(text, Sequence) and not isinstance(text, str):
            lines = list(text)
        out[slot] = tuple(lines)
        for one in lines:
            if not isinstance(one, str):
                raise InputError(f"page(): {where}= takes text, not {one!r}.")
            line(one, f"page(): {where}=", dict.fromkeys(NAMES, ""), FIELDS)
    return out


def bands(
    said: Mapping[str, tuple[str, ...]], where: str, look: Look
) -> tuple[Band, ...]:
    """One band for each line, from the top. A shorter side ends earlier."""
    if not any(said.values()):
        return ()
    known = _known()
    sides = {
        slot: [line(text, f"page(): {where}=", known, FIELDS) for text in lines]
        for slot, lines in said.items()
    }
    count = max(len(lines) for lines in sides.values())
    every = (
        Band(**{s: v[i] for s, v in sides.items() if i < len(v)}, look=look)
        for i in range(count)
    )
    return tuple(band for band in every if band.slots)


def _known() -> dict[str, str]:
    path = getattr(sys.modules.get("__main__"), "__file__", None)
    program = Path(path).resolve() if path else None
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    now = (
        dt.datetime.fromtimestamp(int(epoch), dt.UTC)
        if epoch
        else dt.datetime.now(dt.UTC)
    )
    # Not %b, which follows the language of the computer.
    month = "JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC"[now.month * 3 - 3 : now.month * 3]
    return {
        "program": program.name if program else "<interactive>",
        "program_path": str(program) if program else "<interactive>",
        "datetime": f"{now:%d}{month}{now:%Y %H:%M:%S}",
    }
