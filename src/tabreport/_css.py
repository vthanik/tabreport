"""From the CSS of an HTML element to the look it has on paper."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Any

from ._colors import NAMES

Lose = Callable[[str], None]
"""Called with the name of something that paper cannot show."""
Css = Mapping[str, str]

SIDES = ("top", "right", "bottom", "left")
RANK = {
    "none": 0,
    "inset": 1,
    "groove": 2,
    "outset": 3,
    "ridge": 4,
    "dotted": 5,
    "dashed": 6,
    "solid": 7,
    "double": 8,
    "hidden": 9,
}
"""Which line wins where two cells meet, if both are equally wide."""

_SIZES = {
    "xx-small": 6.75,
    "x-small": 7.5,
    "small": 9.75,
    "medium": 12.0,
    "large": 13.5,
    "x-large": 18.0,
    "xx-large": 24.0,
    "xxx-large": 36.0,
}
_MONO = dict(zip(_SIZES, (6.75, 7.5, 9.0, 9.75, 12.0, 15.0, 19.5, 29.25), strict=True))
"""Browsers use smaller named sizes when the font is only `monospace`."""
_WIDTHS = {"thin": 0.75, "medium": 2.25, "thick": 3.75}
_UNITS = {"px": 0.75, "pt": 1, "in": 72, "cm": 72 / 2.54, "mm": 72 / 25.4}
_UNITS |= {"pc": 12, "rem": 12}

# Settings that place a table on a web page and mean nothing on paper.
_WEB = re.compile(
    r"-(webkit|moz|ms|o)-.*|--.*|align-.*|justify-.*|flex.*|grid.*|gap|overflow.*"
    r"|margin.*|(min|max)-(width|height)|border-(collapse|spacing)|box-sizing"
    r"|break-inside|page-break-inside|caption-side|cursor|clear|float|display|order"
    r"|empty-cells|pointer-events|position|top|right|bottom|left|table-layout"
    r"|user-select|width|word-(break|wrap)|z-index|font-(variant-numeric"
    r"|feature-settings|smooth)|text-decoration-(thickness|color|style)"
    r"|text-underline-.*|text-overflow|transition.*|animation.*|outline.*"
    r"|content-visibility|scroll.*|vertical-align"
    r"|border-(top|right|bottom|left)-(style|width|color)"
)


@dataclass(frozen=True, slots=True)
class Line:
    """A border. Without a colour it cannot be seen, but wins over weaker ones."""

    style: str
    width: float
    color: str | None


@dataclass(frozen=True, slots=True)
class Style:
    """How an element looks. Colours are opaque, lengths in points.

    The settings down to ``hidden`` go on to the elements inside.
    """

    color: str = "#000000"
    under: str = "#FFFFFF"
    """The colour behind the text."""
    fonts: tuple[str, ...] = ("Arial",)
    size: float = 12.0
    bold: bool = False
    italic: bool = False
    underline: bool = False
    strike: bool = False
    align: str = "left"
    transform: str = "none"
    small_caps: bool = False
    wrap: bool = True
    pre: bool = False
    indent: float = 0.0
    share: float = 0.0
    """An indent as a part of the width of the column."""
    variables: Mapping[str, str] = field(default_factory=dict)
    hidden: bool = False
    valign: str = ""
    rotate: int = 0
    height: float = 0.0
    pads: tuple[float, ...] = (0.0, 0.0, 0.0, 0.0)
    borders: tuple[Line | None, ...] = (None, None, None, None)


@lru_cache(maxsize=1 << 14)
def parse(text: str) -> dict[str, str]:
    """A ``style`` attribute, with short forms written out. The last one wins."""
    out: dict[str, str] = {}
    # A semicolon inside quotes or brackets, as in url(data:;base64,), stays.
    parts = re.findall(
        r"""(?:[^;"'(]|"[^"]*"|'[^']*'|\((?:[^()]|\([^()]*\))*\))+""", text
    )
    for part in parts:
        name, colon, value = part.partition(":")
        if colon:
            value = re.sub(r"\s*!\s*important$", "", value.strip(), flags=re.I)
            out |= _long(name.strip(), value)
    return out


def _words(text: str) -> list[str]:
    """Parts of a value, with ``rgb(1, 2, 3)`` in one piece."""
    return re.findall(r"(?:[^\s(]|\([^)]*\))+", text)


def _long(name: str, value: str) -> dict[str, str]:
    if name.startswith("--"):
        return {name: value}
    name = name.lower()
    words = _words(value)
    if not words:
        return {}
    if name == "padding" or name in ("border-style", "border-width", "border-color"):
        top, right, bottom, left = (
            words[0],
            words[1 % len(words)],
            words[2 % len(words)] if len(words) > 2 else words[0],
            words[3] if len(words) > 3 else words[1 % len(words)],
        )
        start, _, end = name.partition("-")
        end = f"-{end}" if end else ""
        four = zip(SIDES, (top, right, bottom, left), strict=True)
        return {f"{start}-{side}{end}": word for side, word in four}
    if name == "border" or name in {f"border-{side}" for side in SIDES}:
        one = {"style": "none", "width": "medium", "color": "currentcolor"}
        for word in words:
            low = word.lower()
            kind = "style" if low in RANK else "color"
            one["width" if border_width(low) is not None else kind] = word
        names = [name] if name != "border" else [f"border-{side}" for side in SIDES]
        return {f"{n}-{key}": word for n in names for key, word in one.items()}
    if name == "background" and color(value) is not None:
        return {"background-color": value}
    if name == "text-decoration-line":
        return {"text-decoration": value}
    return {name: value}


# ---- values -----------------------------------------------------------------


def _known(value: str, variables: Mapping[str, str]) -> str:
    """``value`` with its variables put in and its sums worked out."""
    inner = r"var\(\s*(--[\w-]+)\s*(?:,((?:[^()]|\([^()]*\))*))?\)"

    def put(found: re.Match[str]) -> str:
        return variables.get(found[1], (found[2] or "").strip())

    for _ in range(20):
        if "var(" not in value:
            break
        value = re.sub(inner, put, value)
    while value != (done := re.sub(_SUM, _worked_out, value)):
        value = done
    return value


_SUM = (
    r"(?:calc)?\(\s*(-?[\d.]+)([a-z%]*)\s*(?:([*/])|(?<=\s)([-+])(?=\s))"
    r"\s*(-?[\d.]+)([a-z%]*)\s*\)"
)


def _worked_out(found: re.Match[str]) -> str:
    a, unit, times, plus, b, other = found.groups()
    x, y = float(a), float(b)
    if plus:
        if unit != other:
            # Two units, such as calc(100% + 6px): nothing to measure it by.
            return found[0]
        return f"{x + y if plus == '+' else x - y:g}{unit}"
    if (unit and other) or (times == "/" and (y == 0 or other)):
        return found[0]
    return f"{x * y if times == '*' else x / y:g}{unit or other}"


def length(text: str, base: float = 12.0) -> float | None:
    """A length in points. ``base`` is what ``%`` and ``em`` are measured by."""
    found = re.fullmatch(r"([-+]?(?:\d+\.?\d*|\.\d+))([a-z%]*)", text.strip().lower())
    if not found:
        return None
    number, unit = float(found[1]), found[2]
    if not unit:
        return 0.0 if number == 0 else None
    # The height of an x and the width of a 0 are about half the font size.
    own = {
        "em": base,
        "ex": base / 2,
        "ch": base / 2,
        "%": base / 100,
        "lh": base * 1.2,
    }
    size = own.get(unit, _UNITS.get(unit))
    return None if size is None else number * size


def border_width(text: str) -> float | None:
    return _WIDTHS.get(text, length(text))


def _font_size(text: str, base: float) -> float | None:
    if text in _SIZES:
        return _SIZES[text]
    return {"smaller": base / 1.2, "larger": base * 1.2}.get(text, length(text, base))


Color = tuple[float, float, float, float]


@lru_cache(maxsize=4096)
def color(text: str) -> Color | None:
    """Red, green, blue and how solid it is, from 0 to 1."""
    text = text.strip().lower()
    if text == "transparent":
        return (0.0, 0.0, 0.0, 0.0)
    if text in NAMES:
        text = "#" + NAMES[text]
    if re.fullmatch(r"#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})", text):
        digits = text[1:]
        if len(digits) <= 4:
            digits = "".join(d * 2 for d in digits)
        r, g, b, a = (int((digits + "ff")[i : i + 2], 16) / 255 for i in range(0, 8, 2))
        return (r, g, b, a)
    found = re.fullmatch(r"(rgb|hsl)a?\((.*)\)", text)
    if not found:
        return None
    raw = [part for part in re.split(r"[ ,/]+", found[2]) if part]
    try:
        values = [float(re.sub(r"(%|deg)$", "", part)) for part in raw]
    except ValueError:
        return None
    if len(values) not in (3, 4):
        return None
    alpha = 1.0
    if len(values) == 4:
        alpha = values[3] / (100 if raw[3].endswith("%") else 1)
    if found[1] == "rgb":
        parts = [
            v / (100 if p.endswith("%") else 255)
            for v, p in zip(values[:3], raw, strict=False)
        ]
    else:
        # From hue, saturation and lightness, as CSS Color 4 defines it.
        s, li = values[1] / 100, values[2] / 100
        ks = [(n + values[0] / 30) % 12 for n in (0, 8, 4)]
        parts = [li - s * min(li, 1 - li) * max(-1, min(k - 3, 9 - k, 1)) for k in ks]
    r, g, b, a = (min(max(v, 0.0), 1.0) for v in (*parts, alpha))
    return (r, g, b, a)


def flat(over: Color, under: str) -> str | None:
    """A colour laid over a solid one. None if nothing of it can be seen."""
    alpha = over[3]
    if alpha == 0:
        return None
    behind = bytes.fromhex(under[1:])
    mixed = (
        c * 255 * alpha + b * (1 - alpha) for c, b in zip(over, behind, strict=False)
    )
    return "#" + "".join(f"{int(c + 0.5):02X}" for c in mixed)


_SYSTEM = {
    "system-ui": "Arial",
    "-apple-system": "Arial",
    "blinkmacsystemfont": "Arial",
    "ui-sans-serif": "Arial",
    "ui-rounded": "Arial",
    "ui-serif": "Times New Roman",
    "ui-monospace": "Courier New",
    "sans-serif": "Arial",
    "serif": "Times New Roman",
    "monospace": "Courier New",
}
"""Names that stand for a font of the computer, which a file cannot name."""


def _fonts(text: str) -> tuple[str, ...]:
    names = (name.strip().strip("\"'").strip() for name in text.split(","))
    known = [_SYSTEM.get(name.lower(), name) for name in names]
    # A font name goes into the file as it is.
    known = [
        n for n in known if n and not re.search(r"[\\{}<>;$%#&~^`|\[\]\x00-\x1f]", n)
    ]
    return tuple(dict.fromkeys(known)) or ("Arial",)


# ---- the look of an element -------------------------------------------------


def look(css: Css, parent: Style, lose: Lose) -> Style:
    """What an element says about itself, laid on what it gets from its parent."""
    variables = parent.variables
    if own := {name: value for name, value in css.items() if name[:2] == "--"}:
        variables = {**variables, **own}
    css = {name: _known(value, variables) for name, value in css.items()}
    out: dict[str, Any] = {"variables": variables}
    # A heading cell is bold until something says otherwise.
    if css.get("font-weight") == "initial":
        css["font-weight"] = "normal"
    css = {n: v for n, v in css.items() if v.lower() not in _NOTHING}
    size = parent.size
    if "font-size" in css:
        named = css["font-size"].lower()
        size = _font_size(named, size) or size
        if named in _SIZES and css.get("font-family", "").lower() == "monospace":
            size = _MONO[named]
        out["size"] = size
    under = parent.under
    pads = [0.0, 0.0, 0.0, 0.0]
    for name, value in css.items():
        low = value.lower()
        kept = True
        if name == "background-color":
            fill = color(value)
            kept = fill is not None
            if fill:
                under = flat(fill, under) or under
        elif name == "font-family":
            out["fonts"] = _fonts(value)
        elif name == "font-weight":
            heavy = low.isdigit() and int(low) >= 600
            out["bold"] = low in ("bold", "bolder") or heavy
        elif name == "font-style":
            out["italic"] = low.startswith(("italic", "oblique"))
        elif name == "text-decoration":
            if "underline" in low:
                out["underline"] = True
            if "line-through" in low:
                out["strike"] = True
            kept = "overline" not in low
        elif name == "text-align":
            side = {"start": "left", "end": "right", "justify": "left"}.get(low, low)
            kept = side in ("left", "center", "right")
            if kept:
                out["align"] = side
        elif name == "vertical-align":
            out["valign"] = low
        elif name == "text-transform":
            kept = low in ("none", "uppercase", "lowercase", "capitalize")
            if kept:
                out["transform"] = low
        elif name == "font-variant":
            out["small_caps"] = "small-caps" in low
        elif name == "white-space":
            out["wrap"] = low not in ("nowrap", "pre")
            out["pre"] = low in ("pre", "pre-wrap", "pre-line", "break-spaces")
        elif name == "text-indent":
            amount = length(low, 1.0 if low.endswith("%") else size)
            kept = amount is not None
            part = low.endswith("%")
            out["share"] = amount if part and amount else 0.0
            out["indent"] = amount if not part and amount else 0.0
        elif name == "writing-mode":
            up = low == "sideways-lr" or "rotate(180deg)" in css.get("transform", "")
            if low.startswith(("vertical", "sideways")):
                out["rotate"] = 90 if up else 270
        elif name == "visibility":
            out["hidden"] = low in ("hidden", "collapse")
        elif name == "opacity":
            kept = low not in ("0", "0%")
            out["hidden"] = parent.hidden or not kept
            kept = not kept or low in ("1", "100%")
        elif name == "transform":
            kept = low == "none" or "writing-mode" in css
        elif name == "height":
            out["height"] = 0.0 if low[-1:] == "%" else length(low, size) or 0.0
        elif name == "line-height":
            # The space between lines is that of the font. A line that is lower
            # than its text matters only for raised marks, which have no effect.
            pass
        elif name[:8] == "padding-":
            amount = length(low, size)
            kept = amount is not None
            pads[SIDES.index(name[8:])] = amount or 0.0
        elif name not in ("color", "font-size") and not _WEB.fullmatch(name):
            kept = low in ("none", "normal", "auto", "0", "0px", "separate")
        if not kept:
            lose(f"the CSS setting '{name}: {value}'")
    out["under"] = under
    # The colour of the text is laid over the background of the same element.
    ink = out["color"] = parent.color
    if "color" in css:
        seen = color(css["color"])
        if seen is None:
            if css["color"].lower() != "currentcolor":
                lose(f"the CSS setting 'color: {css['color']}'")
        else:
            solid = flat(seen, under)
            ink = out["color"] = solid or ink
            out["hidden"] = out.get("hidden", parent.hidden) or solid is None
    out["borders"] = _borders(css, ink, under)
    out["pads"] = tuple(pads)
    fresh = {"valign": "", "rotate": 0, "height": 0.0}
    return replace(parent, **{**fresh, **out})


_NOTHING = {"inherit", "initial", "unset", "revert", ""}


def _borders(css: Css, ink: str, under: str) -> tuple[Line | None, ...]:
    out: list[Line | None] = []
    for side in SIDES:
        style = css.get(f"border-{side}-style", "none").lower()
        width = border_width(css.get(f"border-{side}-width", "medium").lower()) or 0.0
        said = css.get(f"border-{side}-color", "currentcolor")
        over = color(said)
        shade = ink if over is None else flat(over, under)
        seen = style in RANK and style != "none" and (width > 0 or style == "hidden")
        out.append(Line(style, width, shade) if seen else None)
    return tuple(out)


_TAGS = {
    "b": {"font-weight": "bold"},
    "caption": {"text-align": "center"},
    "th": {"font-weight": "bold", "text-align": "center"},
    "i": {"font-style": "italic"},
    "u": {"text-decoration": "underline"},
    "a": {"text-decoration": "underline", "color": "#0000EE"},
    "s": {"text-decoration": "line-through"},
    "code": {"font-family": "monospace"},
    "pre": {"font-family": "monospace", "white-space": "pre"},
    "small": {"font-size": "smaller"},
    "big": {"font-size": "larger"},
    "mark": {"background-color": "#FFFF00"},
    "h1": {"font-size": "2em", "font-weight": "bold"},
    "h2": {"font-size": "1.5em", "font-weight": "bold"},
    "h3": {"font-size": "1.17em", "font-weight": "bold"},
    "h4": {"font-weight": "bold"},
}
_TAGS |= {"strong": _TAGS["b"], "ins": _TAGS["u"], "h5": _TAGS["h4"], "h6": _TAGS["h4"]}
_TAGS |= dict.fromkeys(("em", "cite", "var", "dfn"), _TAGS["i"])
_TAGS |= dict.fromkeys(("strike", "del"), _TAGS["s"])
_TAGS |= dict.fromkeys(("kbd", "samp"), _TAGS["code"])


def with_tag(tag: str, css: Css) -> Css:
    """What a browser says about a tag by itself, under what the element says."""
    own = _TAGS.get(tag)
    return {**own, **css} if own else css
