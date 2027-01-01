r"""LaTeX: each table is a part of an article, for ``\input{table.tex}``.

``great_tables`` writes the table. Here come the signs that LaTeX stops at, and the line
beside the row labels goes, because the tables of articles have none.
"""

from __future__ import annotations

import re
import warnings
from collections.abc import Sequence
from typing import TYPE_CHECKING

from .._errors import warn

if TYPE_CHECKING:
    from great_tables import GT

_NAMED = {
    "\N{MINUS SIGN}": "-", "≤": r"\leq", "≥": r"\geq", "≠": r"\neq", "≈": r"\approx",
    "∞": r"\infty", "√": r"\surd", "∆": r"\Delta", "Δ": r"\Delta", "Σ": r"\Sigma",
    "Φ": r"\Phi", "Ψ": r"\Psi", "Ω": r"\Omega", "α": r"\alpha", "β": r"\beta",
    "γ": r"\gamma", "δ": r"\delta", "ε": r"\varepsilon", "ζ": r"\zeta", "η": r"\eta",
    "θ": r"\theta", "κ": r"\kappa", "λ": r"\lambda", "μ": r"\mu", "ν": r"\nu",
    "ξ": r"\xi", "π": r"\pi", "ρ": r"\rho", "σ": r"\sigma", "τ": r"\tau",
    "φ": r"\varphi", "χ": r"\chi", "ψ": r"\psi", "ω": r"\omega",
}  # fmt: skip
_SIGNS = {ord(sign): f"${name}$" for sign, name in _NAMED.items()} | {
    0x2002: r"\enspace{}", 0x2003: r"\quad{}", 0x2007: r"\phantom{0}",
    0x2009: r"\,", 0x202F: r"\,",
}  # fmt: skip
_LINE_DOWN = re.compile(r"(\\extracolsep\{\\fill\}\}l+|\\multicolumn\{\d+\}\{l)\|")


def render(tables: Sequence[GT]) -> bytes:
    return "\n".join(map(_one, tables)).encode()


def _one(table: GT) -> str:
    with warnings.catch_warnings(record=True) as lost:
        warnings.simplefilter("always")
        text = table.as_latex()
    if any("Styles" in str(one.message) for one in lost):
        warn("A .tex file has no bold text and no colours in its cells.")
    return _LINE_DOWN.sub(r"\1", text).translate(_SIGNS).strip() + "\n"
