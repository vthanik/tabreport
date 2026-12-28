"""Which kind of file Quarto is making, if it is Quarto that runs us."""

from __future__ import annotations

import json
import os
from pathlib import Path

_WEB = ("html", "revealjs", "dashboard", "email", "epub")


def quarto_target() -> str:
    """``"html"``, ``"docx"``, ``"typst"``, ``"pdf"``, ..., or ``""`` if not known.

    Quarto 1.8 and newer names a file that says it.
    """
    path = os.environ.get("QUARTO_EXECUTE_INFO")
    if not path:
        return ""
    try:
        told = json.loads(Path(path).read_text("utf-8"))
        target = told["format"]["identifier"]["base-format"]
    except (OSError, ValueError, KeyError, TypeError):
        return ""
    return "html" if target.startswith(_WEB) else str(target)
