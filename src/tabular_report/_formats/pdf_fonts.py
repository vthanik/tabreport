"""Find the fonts of this computer and make them ready for a PDF.

Nothing comes with the package. Courier New, Arial and Times New Roman are on
every Mac and Windows computer. The free Liberation fonts, and Cousine, Arimo and
Tinos, have the same widths and can be installed on Linux.
"""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from threading import RLock

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFError, TTFont

from .._errors import TabularReportError, warn
from .._measure import FAMILIES, generic

# Names of the files for normal, bold, italic, and bold italic. Written without
# case, spaces, "-" and "_".
_FILES = {
    "mono": (
        ("couriernew", "couriernewbold", "couriernewitalic", "couriernewbolditalic"),
        ("cour", "courbd", "couri", "courbi"),
        (
            "liberationmonoregular",
            "liberationmonobold",
            "liberationmonoitalic",
            "liberationmonobolditalic",
        ),
        ("cousineregular", "cousinebold", "cousineitalic", "cousinebolditalic"),
    ),
    "sans": (
        ("arial", "arialbold", "arialitalic", "arialbolditalic"),
        ("arial", "arialbd", "ariali", "arialbi"),
        (
            "liberationsansregular",
            "liberationsansbold",
            "liberationsansitalic",
            "liberationsansbolditalic",
        ),
        ("arimoregular", "arimobold", "arimoitalic", "arimobolditalic"),
    ),
    "serif": (
        (
            "timesnewroman",
            "timesnewromanbold",
            "timesnewromanitalic",
            "timesnewromanbolditalic",
        ),
        ("times", "timesbd", "timesi", "timesbi"),
        (
            "liberationserifregular",
            "liberationserifbold",
            "liberationserifitalic",
            "liberationserifbolditalic",
        ),
        ("tinosregular", "tinosbold", "tinositalic", "tinosbolditalic"),
    ),
}
# Above and below the baseline, and between lines, as Word has it for 1 pt text.
_HEIGHTS = {
    "mono": (0.833, 0.300, 0.0),
    "sans": (0.905, 0.212, 0.033),
    "serif": (0.891, 0.216, 0.042),
}
_SPACES = dict.fromkeys(map(ord, "\u2002\u2003\u2004\u2005\u2006\u2007\u2008"), " ")
_SPACES |= dict.fromkeys(map(ord, "\u2009\u200a\u202f\u205f\u3000\t"), " ")
_INSTEAD: dict[int, str] = {
    **_SPACES,
    **dict.fromkeys(map(ord, "\u2010\u2011\u2212"), "-"),
    **dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufe0e\ufe0f\ufeff"), ""),
}


# Fonts with many signs: of a Mac, of Windows, and of Linux.
_SPARE = ("Arial Unicode", "Segoe UI Symbol", "seguisym", "DejaVu Sans")


@dataclass(frozen=True, slots=True)
class Face:
    """One font of the PDF. Widths are in 1/1000 of the size."""

    name: str
    widths: dict[int, float]
    above: float
    below: float
    gap: float

    def width(self, text: str) -> float:
        widths = self.widths
        return sum(widths[ord(char)] for char in self.shown(text))

    def shown(self, text: str) -> str:
        """``text`` with only the characters this font has."""
        widths = self.widths
        if all(ord(char) in widths for char in text):
            return text
        return "".join(
            char if ord(char) in widths else _INSTEAD.get(ord(char), "?")
            for char in text
        )

    def split(self, text: str) -> list[tuple[Face, str]]:
        """``text`` by font: signs that this one has not come from another."""
        if all(ord(char) in self.widths for char in text):
            return [(self, text)]
        out: list[tuple[Face, str]] = []
        for char in text:
            own = self._other(char) or self
            if out and out[-1][0] is own:
                char = out.pop()[1] + char
            out.append((own, char))
        return out

    def _other(self, char: str) -> Face | None:
        """Another font for a character, as Word does it by itself."""
        if ord(char) in self.widths or ord(char) in _INSTEAD or char == "\n":
            return None
        spare = (_spare(name) for name in _SPARE)
        return next((f for f in spare if f and ord(char) in f.widths), None)

    def check(self, text: str) -> None:
        """Warn about characters that cannot be shown."""
        known = self.widths
        lost = [
            char
            for char in dict.fromkeys(text)
            if ord(char) not in known
            and ord(char) not in _INSTEAD
            and char != "\n"
            and not self._other(char)
        ]
        if lost:
            names = ", ".join(f"{c} (U+{ord(c):04X})" for c in lost)
            warn(
                f"The font {self.name.split(':')[1]} has no {names}, and no other "
                f"font of this computer has it for a PDF. It shows '?' instead."
            )


_LOCK = RLock()
_FACES: dict[tuple[str, bool, bool], Face] = {}


def face(font: str, bold: bool, italic: bool) -> Face:
    known = generic(font)
    key = (known[1] if known else font, bold, italic)
    if key not in _FACES:
        with _LOCK:
            if key not in _FACES:
                _FACES[key] = _load(*key)
    return _FACES[key]


def _spare(name: str) -> Face | None:
    return face(name, False, False) if installed(name) else None


def _load(kind: str, bold: bool, italic: bool) -> Face:
    ours = kind in FAMILIES
    path = (_find(kind) if ours else installed(kind) or ())[bold + 2 * italic]
    # A name of our own, so that nothing changes for the rest of the program.
    named = FAMILIES[kind][0] if ours else kind
    name = f"tabular-report:{named}:{bold:d}{italic:d}"
    try:
        font = TTFont(name, str(path))
    except TTFError as error:
        raise TabularReportError(f"Cannot read the font {path}: {error}") from error
    pdfmetrics.registerFont(font)
    known = font.face.charWidths
    widths = {code: known[code] for code in font.face.charToGlyph if code in known}
    if ours:
        return Face(name, widths, *_HEIGHTS[kind])
    return Face(name, widths, font.face.ascent / 1000, -font.face.descent / 1000, 0.0)


@lru_cache(maxsize=256)
def installed(font: str) -> tuple[Path, ...] | None:
    """The files of another font, if this computer has it in a form for PDF.

    A font without a file for bold or italic is shown without it.
    """
    stem = _stem(font)
    found = _files()
    for ends in (
        ("", "bold", "italic", "bolditalic"),
        ("regular", "bold", "italic", "bolditalic"),
        ("", "b", "i", "z"),
    ):
        plain = found.get(stem + ends[0])
        if plain is None:
            continue
        four = tuple(found.get(stem + end, plain) for end in ends)
        if four[1:] == (plain,) * 3 and ends[1] == "bold":
            four = tuple(found.get(stem + end, plain) for end in ("", "b", "i", "z"))
        try:
            for path in dict.fromkeys(four):
                TTFont("tabular-report", str(path))
        except TTFError:
            return None
        return four
    return None


@lru_cache(maxsize=1)
def _files() -> dict[str, Path]:
    out: dict[str, Path] = {}
    for folder in _folders():
        for path in folder.rglob("*"):
            if path.suffix.lower() == ".ttf":
                out.setdefault(_stem(path.stem), path)
    return out


def _stem(name: str) -> str:
    return re.sub(r"[\s_-]", "", name.lower())


def _find(kind: str) -> tuple[Path, ...]:
    found: dict[str, Path] = {}
    for folder in _folders():
        for path in folder.rglob("*"):
            if path.suffix.lower() == ".ttf":
                found.setdefault(_stem(path.stem), path)
        for names in _FILES[kind]:
            if all(name in found for name in names):
                return tuple(found[name] for name in names)
    names = FAMILIES[kind]
    raise TabularReportError(
        f"A PDF needs the font {names[0]} or {names[-1]}, and this computer has "
        f"neither. On Linux, install the Liberation fonts: 'apt install "
        f"fonts-liberation' or 'dnf install liberation-fonts'. RTF and Word files "
        f"can be written without it."
    )


def _folders() -> Iterator[Path]:
    home = Path.home()
    if sys.platform == "darwin":
        folders = [
            Path("/System/Library/Fonts/Supplemental"),
            Path("/Library/Fonts"),
            home / "Library/Fonts",
        ]
    elif sys.platform == "win32":
        folders = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"]
        if local := os.environ.get("LOCALAPPDATA"):
            folders.append(Path(local) / "Microsoft/Windows/Fonts")
    else:
        folders = [
            Path("/usr/share/fonts"),
            Path("/usr/local/share/fonts"),
            home / ".local/share/fonts",
            home / ".fonts",
        ]
    return (folder for folder in folders if folder.is_dir())
