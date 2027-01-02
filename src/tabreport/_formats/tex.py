r"""LaTeX: each table is a part of an article, for ``\input{table.tex}``.

``great_tables`` writes the table. Here come the signs that LaTeX stops at. The line
beside the row labels goes, because the tables of articles have none. The fixed size of
the text and the fixed width go too. The title and the notes are as wide as the table,
which LaTeX measures in a box, and never wider than the text of the article.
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
    "φ": r"\varphi", "χ": r"\chi", "ψ": r"\psi", "ω": r"\omega", "ι": r"\iota",
    "υ": r"\upsilon", "ϕ": r"\phi", "Γ": r"\Gamma", "Θ": r"\Theta", "Λ": r"\Lambda",
    "Ξ": r"\Xi", "Π": r"\Pi", "∑": r"\sum", "∼": r"\sim", "∓": r"\mp", "⩽": r"\leq",
    "⩾": r"\geq", "≪": r"\ll", "≫": r"\gg", "∈": r"\in", "∩": r"\cap", "∪": r"\cup",
    "∝": r"\propto", "≡": r"\equiv", "∂": r"\partial", "∗": r"\ast", "⋅": r"\cdot",
    "○": r"\bigcirc", "●": r"\bullet", "′": "'", "″": "''",
    "⇒": r"\Rightarrow", "↔": r"\leftrightarrow",
}  # fmt: skip
_NAMED |= {a: f"^{{{b}}}" for a, b in zip("⁰⁴⁵⁶⁷⁸⁹⁺⁻ⁿ", "0456789+-n", strict=True)}
_NAMED |= {a: f"_{{{b}}}" for a, b in zip("₀₁₂₃₄₅₆₇₈₉₊₋", "0123456789+-", strict=True)}
SIGNS = (
    ("\ue000", "\ue001"),
    "\ue002",
    ("\ue003", "\ue004"),
    ("\ue005", "\ue001"),
    ("\ue006", "\ue001"),
    "\ue007",
)
"""Nobody types them: around bold words, a new line, around a label of several lines,
around raised words, around words in italics, and a line above a row. Here they become
commands."""
_SIGNS = {ord(sign): f"${name}$" for sign, name in _NAMED.items()} | {
    0x2002: r"\enspace{}", 0x2003: r"\quad{}", 0x2007: r"\phantom{0}",
    0x2009: r"\,", 0x202F: r"\,", 0xA0: "~", ord("|"): r"\textbar{}",
    0xE000: r"\textbf{", 0xE001: "}", 0xE002: r" \\ ", 0xE004: r"\end{tabular}",
    0xE005: r"\textsuperscript{", 0xE006: r"\textit{",
    0xE007: r"\midrule ",
}  # fmt: skip
_KNOWN = re.compile(
    r"[\x00-\x7E¡-ªÀ-ÏÑ-Ýß-ïñ-ýÿ-ăĆ-ďĒ-ėĚ-ĥĨ-ĭİ-ķĹ-ľŁ-ňŌ-ťŨ-űŴ-ž¬-º¼-¿ƒȘ-ț"
    r"‐-―‘’“”†‡•…‰₩₫€₱℃№™\u2126℮←-↓]+"
)
"""What pdflatex prints without a package. I tried each sign."""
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
\dimen0=\wd8 \ifdim\dimen0>\linewidth \dimen0=\linewidth\fi
\begin{{minipage}}{{\dimen0}}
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
        warn(
            "A .tex file has no colours, no lines of borders() and no underlined or "
            "slanted cells."
        )
    for old, new in _CHANGES:
        text = re.sub(old, new, text)
    text = _TABLE.sub(_measured, text).translate(_SIGNS)
    text = re.sub("\ue003([lcr])", r"\\begin{tabular}[b]{@{}\1@{}}", text)
    if odd := sorted(set(_KNOWN.sub("", text))):
        warn(
            f"pdflatex can stop at {', '.join(map(repr, odd))}. Write it in another "
            r"way. Letters such as 'ą' need \usepackage[T1]{fontenc} in the article."
        )
    # LaTeX drops a space at the end of a cell, and reads "[" after a line as a length.
    text = re.sub(r"~(?=\}* (?:&|\\\\))", r"\\phantom{.}", text)
    return re.sub(r"(\\\\\s*)(?=[\[*])(?!\[[\d.]+pt\])", r"\1{}", text).strip() + "\n"


def _measured(found: re.Match[str]) -> str:
    part = found.groupdict()
    part["columns"] = part["columns"].replace("|", "")
    part["title"] = part["title"].strip() and part["title"].strip() + "\n"
    notes = part["notes"].strip().removesuffix(r"\\")
    part["notes"] = notes and "\n\n\\smallskip\n" + notes
    return _ARTICLE.format(**part)
