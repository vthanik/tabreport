"""Which kind of file Quarto is making, if it is Quarto that runs us."""

from __future__ import annotations

import json
import os
from pathlib import Path

_WEB = ("html", "revealjs", "dashboard", "email", "epub")


_CLICKS = ("html", "revealjs", "dashboard")
_SAYS = ("QUARTO_EXECUTE_INFO", "QUARTO_DOCUMENT_PATH", "QUARTO_FIG_WIDTH")


def in_quarto() -> bool:
    """Is a Quarto document made? Programs that only know Quarto set other names."""
    return any(name in os.environ for name in _SAYS)


def can_click() -> bool:
    """Does Quarto make a page for a browser, where a button works?"""
    return _format().startswith(_CLICKS)


def quarto_target() -> str:
    """``"html"``, ``"docx"``, ``"typst"``, ``"pdf"``, ..., or ``""`` if not known."""
    target = _format()
    return "html" if target.startswith(_WEB) else target


def _format() -> str:
    """The name that Quarto has for it. 1.8 and newer names a file that says it."""
    path = os.environ.get("QUARTO_EXECUTE_INFO")
    if not path:
        return ""
    try:
        told = json.loads(Path(path).read_text("utf-8"))
        target = told["format"]["identifier"]["base-format"]
    except (OSError, ValueError, KeyError, TypeError):
        return ""
    return str(target)
