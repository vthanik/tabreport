"""Find the fonts of this computer and make them ready for a PDF.

Nothing comes with the package. Courier New, Arial and Times New Roman are on
every Mac and Windows computer. The free Liberation fonts, and Cousine, Arimo and
Tinos, have the same widths and can be installed on Linux. Without them, Courier,
Helvetica or Times of a Mac is taken. Every other font is found by the name that it
has in Word.
"""

from __future__ import annotations

import os
import re
import struct
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from threading import RLock
from typing import Any

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFError, TTFont, TTFontFile

from .._errors import ReportError, warn
from .._measure import FAMILIES, FIGURE, generic, letters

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
    """One font of the PDF. Widths are in 1/1000 of the size.

    ``digit`` is the width of every digit, and of the space that stands for one. It is
    0 for our three families, whose digits are as wide as two spaces, or as one.
    """

    name: str
    widths: dict[int, float]
    above: float
    below: float
    gap: float
    digit: float = 0.0
    file: tuple[Path, int] | None = None

    def width(self, text: str) -> float:
        return sum(wide for _, wide in self.parts(text))

    def parts(self, text: str) -> list[tuple[str, float]]:
        """``text`` as it is drawn, with widths.

        Many fonts have no space as wide as a digit, so its place stays empty.
        """
        parts = re.split(f"({FIGURE})", text) if self.digit else [text]
        out = []
        for part in parts:
            if self.digit and part == FIGURE:
                out.append(("", self.digit))
            elif part:
                shown = self.shown(part)
                out.append((shown, sum(self.widths[ord(char)] for char in shown)))
        return out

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
        if _MEASURING.get():
            return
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
_FACES: dict[tuple[str, bool, bool, bool], Face] = {}
_MEASURING: ContextVar[bool] = ContextVar("measuring", default=False)


@contextmanager
def measuring() -> Iterator[None]:
    """Inside of it, a font is only asked how large its letters are, and not drawn.

    So no warning says what a PDF cannot show, and our three fonts need no file.
    """
    token = _MEASURING.set(True)
    try:
        yield
    finally:
        _MEASURING.reset(token)


def face(font: str, bold: bool, italic: bool) -> Face:
    known = generic(font)
    key = (known[1] if known else font, bold, italic, _MEASURING.get())
    if key not in _FACES:
        with _LOCK:
            if key not in _FACES:
                _FACES[key] = _load(*key[:3])
    return _FACES[key]


def _spare(name: str) -> Face | None:
    return face(name, False, False) if _by_file(name) and installed(name) else None


def _load(kind: str, bold: bool, italic: bool) -> Face:
    ours = kind in FAMILIES
    try:
        four = _find(kind) if ours else installed(kind)
    except ReportError:
        if not _MEASURING.get():
            raise
        return Face("", letters(kind, bold, italic), *_HEIGHTS[kind])
    if not four:
        raise ReportError(
            f"A PDF holds its fonts, and this computer has no font {kind!r} in a file "
            "that a PDF can take (.ttf or .ttc). Install it, or use 'Arial', 'Times "
            "New Roman' or 'Courier New'."
        )
    path, place = four[bold + 2 * italic]
    thin = bold and not ours and (path, place) == four[2 * italic]
    if thin and not _MEASURING.get():
        warn(
            f"This computer has no bold form of the font {kind!r}. Bold text is "
            "printed in normal letters in a PDF."
        )
    # Two names or two styles can have one file, which a PDF takes only once.
    for one in _FACES.values():
        if one.file == (path, place):
            return one
    # A name of our own, so that nothing changes for the rest of the program.
    named = FAMILIES[kind][0] if ours else kind
    name = f"tabreport:{named}:{bold:d}{italic:d}"
    try:
        font = TTFont(name, str(path), subfontIndex=place)
    except TTFError as error:
        raise ReportError(f"Cannot read the font {path}: {error}") from error
    digit = 0.0 if ours else _even(font.face)
    # registerFont() shares a font with everybody who has one of the same inner name.
    # Ours can have other widths, so it must stay apart.
    pdfmetrics._fonts[name] = font
    known = font.face.charWidths
    widths = {code: known[code] for code in font.face.charToGlyph if code in known}
    if ours:
        return Face(name, widths, *_HEIGHTS[kind])
    return Face(name, widths, *_heights(font.face), digit, (path, place))


def _heights(face: Any) -> tuple[float, float, float]:
    """How far a font reaches above and below its line, and the space to the next.

    From the table that Word uses. ``face.ascent`` is another, smaller height.
    """
    face.seek_table("hhea", 4)
    above, below, gap = (face.read_short() / face.unitsPerEm for _ in range(3))
    return above, -below, gap


def _even(face: Any) -> float:
    """Give all digits of a font the width of the widest, so that numbers line up.

    A narrow digit, such as the 1 of Inter, stands in the middle of its place. Only
    the copy in the PDF is changed, as the "tabular numbers" of a font do it.
    """
    glyphs = {ord(d): face.charToGlyph.get(ord(d)) for d in "0123456789"}
    if None in glyphs.values():
        return 0.0
    digit = float(max(face.charWidths[code] for code in glyphs))
    for code, glyph in glyphs.items():
        room = digit - face.charWidths[code]
        if room:
            unit = face.unitsPerEm / 1000
            # The distance at the left is a signed number, read as one without a sign.
            left = (face.hmetrics[glyph][1] + round(room * unit / 2)) & 0xFFFF
            face.hmetrics[glyph] = (round(digit * unit), left)
            face.charWidths[code] = digit
    return digit


@lru_cache(maxsize=256)
def installed(font: str) -> tuple[tuple[Path, int], ...] | None:
    """The files of another font, if this computer has it in a form for PDF.

    Each comes with the place of the font in its file. A font without a file for bold
    or italic is shown without it.
    """
    for four in (_by_file(font), _by_name(font)):
        try:
            for path, place in dict.fromkeys(four or ()):
                TTFont("tabreport", str(path), subfontIndex=place)
        except TTFError:
            continue
        if four:
            return four
    return None


@lru_cache(maxsize=256)
def serif(font: str) -> bool:
    """Whether the file of a font says that its letters have strokes at their ends."""
    four = installed(font)
    if not four:
        return False
    path, place = four[0]
    file = TTFontFile(str(path), charInfo=0, subfontIndex=place)
    if "OS/2" not in file.table:
        return False
    # The class of the font, and the first two numbers of its PANOSE.
    said = file.get_table("OS/2")
    return said[30] in (1, 2, 3, 4, 5, 7) or (said[32] == 2 and 2 <= said[33] <= 10)


def _by_name(font: str) -> tuple[tuple[Path, int], ...] | None:
    styles = _names().get(_stem(font), {})
    if 0 not in styles:
        return None
    plain = styles[0]
    bold, italic = styles.get(1, plain), styles.get(2, plain)
    return plain, bold, italic, styles.get(3, bold if 1 in styles else italic)


def _by_file(font: str) -> tuple[tuple[Path, int], ...] | None:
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
        return tuple((path, 0) for path in four)
    return None


_STYLES = {
    **dict.fromkeys(("regular", "normal", "roman", "book", "plain"), 0),
    "bold": 1,
    **dict.fromkeys(("italic", "oblique"), 2),
    **dict.fromkeys(("bolditalic", "boldoblique"), 3),
}


_OF_A_MAC = (
    Path("/System/Library/Fonts"),
    Path("/Applications/Microsoft Word.app/Contents/Resources/DFonts"),
)
"""More folders for a font that is asked for by its name, such as Calibri."""


@lru_cache(maxsize=1)
def _names() -> dict[str, dict[int, tuple[Path, int]]]:
    """The files by the name that a font has in Word, then by bold and italic."""
    out: dict[str, dict[int, tuple[Path, int]]] = {}
    for folder in (*_folders(), *filter(Path.is_dir, _OF_A_MAC)):
        for path in sorted(folder.rglob("*")):
            if path.suffix.lower() not in (".ttf", ".ttc"):
                continue
            try:
                for place, name, style in _titles(path):
                    if (kind := _STYLES.get(_stem(style))) is not None:
                        out.setdefault(_stem(name), {}).setdefault(kind, (path, place))
            except (OSError, struct.error, UnicodeDecodeError):
                continue  # A broken file, or one that we may not read.
    return out


def _titles(path: Path) -> Iterator[tuple[int, str, str]]:
    """Place, name and style of each font in a file, from its table of names."""
    with path.open("rb") as file:

        def at(place: int, form: str) -> tuple[Any, ...]:
            file.seek(place)
            return struct.unpack(form, file.read(struct.calcsize(form)))

        starts: tuple[int, ...] = (0,)
        if at(0, ">4s")[0] == b"ttcf":
            starts = at(12, f">{at(8, '>I')[0]}I")
        for place, start in enumerate(starts):
            tables = {}
            for i in range(at(start + 4, ">H")[0]):
                tag, _, offset, _ = at(start + 12 + 16 * i, ">4sIII")
                tables[tag] = offset
            if b"name" not in tables:
                continue
            base = tables[b"name"]
            _, count, texts = at(base, ">HHH")
            said: dict[int, str] = {}
            for i in range(count):
                system, _, tongue, what, size, offset = at(base + 6 + 12 * i, ">6H")
                windows = (system, tongue) == (3, 0x409)
                if what in (1, 2) and (windows or (system, tongue) == (1, 0)):
                    file.seek(base + texts + offset)
                    raw = file.read(size)
                    if windows:
                        said[what] = raw.decode("utf-16-be")
                    else:
                        said.setdefault(what, raw.decode("mac-roman"))
            if len(said) == 2:
                yield place, said[1], said[2]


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


def _find(kind: str) -> tuple[tuple[Path, int], ...]:
    found: dict[str, Path] = {}
    for folder in _folders():
        for path in folder.rglob("*"):
            if path.suffix.lower() == ".ttf":
                found.setdefault(_stem(path.stem), path)
        for names in _FILES[kind]:
            if all(name in found for name in names):
                return tuple((found[name], 0) for name in names)
    names = FAMILIES[kind]
    # Courier of a Mac, or Nimbus as .ttf. Linux has Nimbus as .otf, which ReportLab
    # cannot take.
    for name in names[1:3]:
        if four := installed(name):
            return four
    raise ReportError(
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
