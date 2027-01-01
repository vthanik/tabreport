r"""LaTeX: each table is a part of an article, for ``\input{table.tex}``.

``great_tables`` writes the table. Here come the signs that LaTeX stops at. The line
beside the row labels goes, because the tables of articles have none. The fixed size of
the text and the fixed width go too. The title and the notes are as wide as the table,
which LaTeX measures in a box.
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
BOLD = "\N{START OF SELECTED AREA}", "\N{END OF SELECTED AREA}"
"""Two signs that nobody types. They stand around the bold part of a title."""
_SIGNS = {ord(sign): f"${name}$" for sign, name in _NAMED.items()} | {
    0x2002: r"\enspace{}", 0x2003: r"\quad{}", 0x2007: r"\phantom{0}",
    0x2009: r"\,", 0x202F: r"\,", ord(BOLD[0]): r"\textbf{", ord(BOLD[1]): "}",
    0xA0: "~",
}  # fmt: skip
_CHANGES = (
    (r"\\fontsize\{[^}]*\}\{[^}]*\}\\selectfont\n*", ""),
    (r"\{\\(?:large|small) ", "{"),
    (r"(\\multicolumn\{\d+\}\{l)\|", r"\1"),
    (r"\\(begin|end)\{minipage\}(\{\\linewidth\})?\n?", ""),
)
_TABLE = re.compile(
    r"(?P<open>\\begin\{table\}\S*\n)(?P<title>.*?)"
    r"\\begin\{tabular\*\}.*?\{\\fill\}\}(?P<columns>[lcr|]+)\}(?P<rows>.*?)"
    r"\\end\{tabular\*\}\n(?P<notes>.*?)(?P<close>\\end\{table\})",
    re.S,
)
_ARTICLE = r"""{open}\centering
\sbox8{{%
\begin{{tabular}}{{@{{}}{columns}@{{}}}}{rows}\end{{tabular}}}}
\begin{{minipage}}{{\wd8}}
{title}\usebox8{notes}
\end{{minipage}}
{close}"""


def render(tables: Sequence[GT]) -> bytes:
    return "\n".join(map(_one, tables)).encode()


def _one(table: GT) -> str:
    with warnings.catch_warnings(record=True) as lost:
        warnings.simplefilter("always")
        text = table.as_latex()
    if any("Styles" in str(one.message) for one in lost):
        warn("A .tex file has no bold text and no colours in its cells.")
    for old, new in _CHANGES:
        text = re.sub(old, new, text)
    text = _TABLE.sub(_measured, text).translate(_SIGNS)
    # LaTeX drops a space at the end of a cell.
    return re.sub(r"~(?= (?:&|\\\\))", r"\\phantom{.}", text).strip() + "\n"


def _measured(found: re.Match[str]) -> str:
    part = found.groupdict()
    part["columns"] = part["columns"].replace("|", "")
    part["title"] = part["title"].strip() and part["title"].strip() + "\n"
    notes = part["notes"].strip().removesuffix(r"\\")
    part["notes"] = notes and "\n\n\\smallskip\n" + notes
    return _ARTICLE.format(**part)
