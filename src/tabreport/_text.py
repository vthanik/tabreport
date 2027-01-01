"""Text as pieces: plain text, Markdown, and ``{name}`` in titles and notes."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import replace
from functools import lru_cache
from typing import TYPE_CHECKING

from ._errors import InputError, warn
from ._model import PLAIN, Field, Look, Piece, Script, Text

if TYPE_CHECKING:
    from markdown_it import MarkdownIt

_CONTROL = re.compile("[\x00-\x08\x0e-\x1f\ufffe\uffff\ud800-\udfff]")
_SAFE_LINK = re.compile(r"(?:https?://|mailto:|#)", re.IGNORECASE)


_ADDRESS = re.compile(
    r"(?<![\w/.@-])(?:(?P<www>www\.)|https?://)[^\s<]*[^\s<.,:;!?'\")*_~]"
    r"|(?<![\w/.@+-])(?P<mail>[\w.+-]+@[\w-]+(?:\.[\w-]+)+)"
)


class Markdown(str):
    """Text that :func:`markdown` marked. All other text prints as it is."""

    __slots__ = ()


def markdown(text: str) -> Markdown:
    """Mark a string so that its Markdown syntax is printed as formatting.

    All other text is printed exactly as written, so that a value such as ``p*`` in the
    data is never changed. Use the result as a title, footnote, label or cell value.

    Args:
        text: Text with Markdown syntax.

            - ``**text**``: bold
            - ``*text*``: italic
            - ``x^2^``: superscript
            - ``H~2~O``: subscript
            - ``~~text~~``: strikethrough
            - ``[text](https://example.com)``: link

    Returns:
        The marked string. It behaves like an ordinary ``str``.

    Examples:
        >>> import pandas as pd
        >>> import tabreport as tr
        >>> age = pd.DataFrame(
        ...     {
        ...         "stat": ["Mean (SD)", "Median"],
        ...         "drug": ["63.3 (9.1)", "64.0"],
        ...         "placebo": ["61.1 (8.9)", "61.0"],
        ...     }
        ... )
        >>> columns = {"drug": "Drug", "placebo": tr.markdown("Placebo^a^")}
        >>> tr.Report(age, row_labels="stat").column_headings(columns)
        ─────────────────────────────────
                      Drug      Placeboᵃ
        ─────────────────────────────────
        Mean (SD)  63.3 (9.1)  61.1 (8.9)
        Median     64.0        61.0
        ─────────────────────────────────
    """
    return Markdown(text)


def clean(text: str, where: str) -> str:
    """Remove characters that no file can hold. Word cannot open them."""
    if text.isprintable():
        return text
    text = text.replace("\r\n", "\n").replace("\x0b", "\n").replace("\x0c", "\n")
    out = _CONTROL.sub("", text)
    if out != text:
        warn(f"Removed control characters from {where}. They cannot be printed.")
    return out


def pieces(text: str, where: str) -> Text:
    """The text of a cell, label, title or note. Plain text is never parsed."""
    done = clean(text, where)
    if isinstance(text, Markdown):
        return _parse(done)
    return (Piece(done),) if done else ()


_SIGNS = re.compile(r"([!-/:-@\[-`{-~])")


def joined(texts: Sequence[str], between: str = "\n") -> str:
    """Several texts as one. If one of them is Markdown, the others still are not."""
    if not any(isinstance(one, Markdown) for one in texts):
        return between.join(texts)
    return Markdown(
        between.join(
            one if isinstance(one, Markdown) else _SIGNS.sub(r"\\\1", one)
            for one in texts
        )
    )


def lines_of(text: str) -> list[str]:
    return [like(text, one) for one in text.split("\n")]


def like(old: str, new: str) -> str:
    """``new`` is Markdown if ``old`` is."""
    return Markdown(new) if isinstance(old, Markdown) else new


def line(
    text: str,
    where: str,
    values: Mapping[str, str] | None = None,
    fields: Sequence[Field] = (),
) -> Text:
    """As `pieces`, for text that can hold ``{name}``. ``{{`` prints ``{``.

    What stands for a name is put in last, so it is never read as Markdown.
    ``fields`` are names that become a `Piece` with a field.
    """
    known = values or {}
    used: list[str] = []
    numbers: list[Field] = []

    def swap(found: re.Match[str]) -> str:
        if found[0] in ("{{", "}}"):
            return found[0][0]
        if found[0][1:-1] in known:
            used.append(known[found[0][1:-1]])
            return "\ue000"
        for name in fields:
            if found[0] == "{" + name + "}":
                numbers.append(name)
                return "\ue001"
        names = ", ".join("{" + name + "}" for name in (*known, *fields))
        raise InputError(
            f"{where} has {found[0]!r}, which is not known here. "
            + (f"Known are {names}. " if names else "")
            + "To print a curly bracket, write it twice."
        )

    done = re.sub(r"\{\{|\}\}|\{[^{}]*\}?|\}", swap, text)
    out = pieces(Markdown(done) if isinstance(text, Markdown) else done, where)
    if used:
        left = iter(used)
        out = tuple(
            replace(p, text=re.sub("\ue000", lambda _: next(left), p.text)) for p in out
        )
    if not numbers:
        return out
    names_left = iter(numbers)
    split: list[Piece] = []
    for piece in out:
        for i, part in enumerate(piece.text.split("\ue001")):
            if i:
                split.append(replace(piece, text="", field=next(names_left)))
            split.append(replace(piece, text=part))
    return tuple(split)


# ---- Markdown ---------------------------------------------------------------


@lru_cache(maxsize=1)
def _reader() -> MarkdownIt:
    from markdown_it import MarkdownIt

    reader = MarkdownIt("commonmark", {"html": True}).enable("strikethrough")
    # start() decides about links, with a warning.
    reader.validateLink = lambda url: True  # type: ignore[method-assign]
    return reader


_LOOKS: dict[str, Look] = {
    "strong": Look(bold=True),
    "b": Look(bold=True),
    "em": Look(italic=True),
    "i": Look(italic=True),
    "u": Look(underline=True),
    "ins": Look(underline=True),
    "s": Look(strike=True),
    "del": Look(strike=True),
    "strike": Look(strike=True),
    "code": Look(font="Courier New"),
}
_SCRIPTS: dict[str, Script] = {"sup": "super", "sub": "sub"}


_RAISED = re.compile(r"(?<!\\)((?:\\\\)*)\^((?:[^\^\s\\]|\\\S)+)\^")
_LOWERED = re.compile(r"(?<![~\\])((?:\\\\)*)~((?:[^~\s\\]|\\\S)+)~(?!~)")


def _parse(text: str) -> Text:
    # The end of the line after <br> is not a second break.
    text = re.sub(r"(<br\s*/?>) *\n", r"\1", text, flags=re.IGNORECASE)
    # A sign with a backslash before it is printed.
    text = _RAISED.sub(r"\1<sup>\2</sup>", text)
    text = _LOWERED.sub(r"\1<sub>\2</sub>", text)
    out: list[Piece] = []
    stack: list[tuple[str, Look, Script | None, str | None]] = [("", PLAIN, None, None)]

    def add(words: str) -> None:
        _, look, script, link = stack[-1]
        own = Piece(words, None if look == PLAIN else look, script, link)
        if out and replace(out[-1], text="") == replace(own, text=""):
            out[-1] = replace(own, text=out[-1].text + words)
        elif words:
            out.append(own)

    def start(tag: str, link: str | None = None) -> None:
        _, look, script, old = stack[-1]
        if tag == "a" and link is not None and not _SAFE_LINK.match(link):
            warn(f"Left out a link to {link!r}; its text is kept.")
            link = None
        stack.append(
            (tag, merge(look, _LOOKS.get(tag)), _SCRIPTS.get(tag, script), link or old)
        )

    def end(tag: str) -> None:
        names = [entry[0] for entry in stack]
        if tag in names[1:]:
            del stack[len(names) - 1 - names[::-1].index(tag) :]

    for block in _reader().parse(text):
        if block.type == "paragraph_open" and out:
            add("\n")
        for token in block.children or ():
            if token.type == "text":
                _bare_links(token.content, start, end, add, stack[-1][3] is not None)
            elif token.type in ("softbreak", "hardbreak"):
                add("\n")
            elif token.type == "code_inline":
                start("code")
                add(token.content)
                end("code")
            elif token.type == "html_inline":
                _tag(token.content, start, end, add)
            elif token.nesting == 1:
                start(token.tag, str(token.attrGet("href") or "") or None)
            elif token.nesting == -1:
                end(token.tag)
        if block.type in ("fence", "code_block", "html_block"):
            add(block.content.rstrip("\n"))
    return tuple(out)


def _bare_links(text: str, start, end, add, inside: bool) -> None:  # type: ignore[no-untyped-def]
    """Addresses written out become links, as on GitHub."""
    at = 0
    for found in () if inside else _ADDRESS.finditer(text):
        add(text[at : found.start()])
        address = found[0]
        kind = "mailto:" if found["mail"] else "http://" if found["www"] else ""
        start("a", kind + address)
        add(address)
        end("a")
        at = found.end()
    add(text[at:])


def _tag(html: str, start, end, add) -> None:  # type: ignore[no-untyped-def]
    found = re.fullmatch(r"<(/?)([a-zA-Z]+)[^>]*>", html)
    name = found[2].lower() if found else ""
    if name == "br":
        add("\n")
    elif found and (name in _LOOKS or name in _SCRIPTS):
        end(name) if found[1] else start(name)


def merge(under: Look, over: Look | None) -> Look:
    """``over`` laid on ``under``; what ``over`` leaves unset shows through."""
    if over is None:
        return under
    names = [n for n in Look.__slots__ if getattr(over, n) is not None]
    return replace(under, **{n: getattr(over, n) for n in names}) if names else under


_SWAP = str.maketrans(".,", ",.")


def swapped(text: str) -> str:
    """``"1,234.5"`` as "1.234,5", and back."""
    return text.translate(_SWAP)
