"""Work the steps of a report out: they become the `Settings` of its layout."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from ._bands import as_band
from ._colors import as_hex
from ._errors import InputError
from ._lines import DEFAULT, changed
from ._measure import named
from ._model import Border, Page
from ._settings import Settings, Style
from ._theme import Step, Theme
from ._words import as_margins, as_width

LOOK = {
    "bold": "bold",
    "italic": "italic",
    "underline": "underline",
    "color": "color",
    "background": "background",
    "fontsize": "size",
    "align": "align",
    "valign": "valign",
}
"""The words of a look, and their names in a `Look`."""
FIXED = ("(continued)",)
"""Texts of the package itself, which ``replace_text()`` can change in every table."""


@dataclass(slots=True)
class Around:
    """What all kinds of reports have: titles, notes, the paper and the theme."""

    says: Settings = field(default_factory=Settings)
    notes: list[str] = field(default_factory=list)
    short: dict[str, str] = field(default_factory=dict)
    """Short forms and their meanings."""
    listed: dict[str, str] = field(default_factory=dict)
    """Those of the theme, for the tables that use them."""
    hidden: set[str] = field(default_factory=set)
    blank: bool = True
    """Do empty lines stand between blocks, if no step says so?"""
    theme_notes: list[str] = field(default_factory=list)
    of_theme: bool = False
    """Is this a step of the theme? What the table does not have is left out then."""

    def change(self, **changes: Any) -> None:
        self.says = replace(self.says, **changes)

    def style(self, part: Any, words: Mapping[str, Any], **where: Any) -> None:
        """Lay the look that a step says on a part of the table."""
        if look := look_of(words):
            self.change(styles=(*self.says.styles, Style(look, part=part, **where)))

    def hide(self, part: str, words: Mapping[str, Any]) -> None:
        if "visible" in words:
            (self.hidden.discard if words["visible"] else self.hidden.add)(part)


def look_of(words: Mapping[str, Any]) -> dict[str, Any]:
    out = {LOOK[word]: value for word, value in words.items() if word in LOOK}
    for name in ("color", "background"):
        if name in out:
            out[name] = as_hex(out[name])
    return out


def in_order(steps: Sequence[Step]) -> tuple[str, list[Step], list[Step]]:
    """The base of the theme, the steps of the theme, and all other steps."""
    base, own = theme_of(steps)
    rest = [one for one in steps if one.name != "theme"]
    done = _with_new_notes([*own, *rest])
    return base, done[: len(own)], done[len(own) :]


def theme_of(steps: Sequence[Step]) -> tuple[str, list[Step]]:
    """The base and the steps of the last theme, on top of that of the study."""
    themes = [one.words["theme"] for one in steps if one.name == "theme"]
    every = [one if isinstance(one, Theme) else Theme(one) for one in themes]
    study = next((one for one in reversed(every) if one.of_study), None)
    own = next((one for one in reversed(every) if not one.of_study), None)
    if own is None or study is None:
        last = own or study or Theme()
        return last.base, [*_OWN.get(last.base, ()), *last.steps]
    named = themes[every.index(own)] == own.base
    if own.base == study.base or (own.base == "clinical" and not named):
        return study.base, [*_OWN.get(study.base, ()), *study.steps, *own.steps]
    # Another base: its paper, letters and lines take the place of those of the study.
    left = [one for one in study.steps if one.name not in _OF_A_BASE]
    return own.base, [*_OWN.get(own.base, ()), *left, *own.steps]


_OF_A_BASE = ("font", "page", "borders", "title", "blank_lines")
"""The steps about what each base theme says itself."""
_OWN: Mapping[str, tuple[Step, ...]] = {
    "journal": (Step("column_headers", (), {"n_text": "(N={n})"}),),
    "fda": (
        Step("row_groups", (), {"bold": False}),
        Step("stat_labels", (), {"names": {"median (min, max)": "Median (min, max)"}}),
    ),
}
"""The steps of a base theme. What a user says wins over them."""


def stat_labels(steps: Sequence[Step]) -> dict[str, Any]:
    """How the names of the statistics print. Any step wins over one of the theme.

    ``"must"``: the names that a step of the table has, not a theme. They must exist.
    """
    _, theme, rest = in_order(steps)
    out: dict[str, Any] = {**SAID_STATS, "names": {}, "must": []}
    for i, (name, _, words) in enumerate((*theme, *rest)):
        if name != "stat_labels":
            continue
        new = words.get("names", {})
        out["names"] |= new
        out["must"] += new if i >= len(theme) else []
        out["visible"] = words.get("visible", out["visible"])
    return out


def theme_decimals(steps: Sequence[Step]) -> list[dict[str, Any]]:
    """What the theme says with ``precision()``, one dictionary for each step."""
    return [one.words for one in in_order(steps)[1] if one.name == "precision"]


SAID_STATS: Mapping[str, Any] = {"names": {}, "visible": True, "must": []}
"""What an object does without ``stat_labels()``."""


def decimal_mark(steps: Sequence[Step]) -> str | None:
    """The mark that the steps ask for. Any step wins over one of the theme."""
    _, theme, rest = in_order(steps)
    said = [one.words.get("decimal_mark") for one in (*theme, *rest)]
    return next(filter(None, reversed(said)), None)


def _with_new_notes(steps: Sequence[Step]) -> list[Step]:
    """``replace_text()`` changes the notes too. "" takes one away."""
    new = new_texts(steps)
    out: list[Step] = []
    for step in steps:
        if step.name == "add_footnote" and new:
            args = [new.get(x, x) if isinstance(x, str) else x for x in step.args]
            step = step._replace(args=tuple(x for x in args if x != ""))
        out.append(step)
    return out


def new_texts(steps: Iterable[Step]) -> dict[str, str]:
    """What every ``replace_text()`` changes. The last one wins for each text."""
    return {
        old: new
        for one in steps
        if one.name == "replace_text"
        for old, new in one.words["changes"].items()
    }


# ---- steps for every kind of report -----------------------------------------


def _title(draft: Around, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    if args:
        draft.change(titles=args)
    draft.style("title", words)
    draft.hide("title", words)


def _add_footnote(
    draft: Around, args: tuple[Any, ...], words: Mapping[str, Any]
) -> None:
    for one in args:
        if isinstance(one, Mapping):
            (draft.listed if draft.of_theme else draft.short).update(one)
        else:
            (draft.theme_notes if draft.of_theme else draft.notes).append(one)
    draft.style("footnote", words)
    draft.hide("footnote", words)


def _band(name: Any) -> Callable[[Around, tuple[Any, ...], Mapping[str, Any]], None]:
    def apply(draft: Around, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
        sides = {k: words[k] for k in ("left", "center", "right") if k in words}
        old = getattr(draft.says, name)
        draft.change(**{name: {**old, **as_band(sides, f"{name}()")}})
        draft.style(name, words)
        draft.hide(name, words)

    return apply


def _page(draft: Around, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    said = {k: words[k] for k in ("size", "orientation") if k in words}
    if "margins" in words:
        said["margins"] = as_margins(words["margins"], "page(): margins=")
    if "fontsize" in words:
        said |= {"font_size": float(words["fontsize"]), "screen_size": None}
    page = replace(draft.says.page, **said)
    if page.available <= 1:
        raise InputError("page(): these margins leave no room for the table.")
    draft.change(page=page)
    if "width" in words:
        width = as_width(words["width"], "page(): width=")
        most = page.available
        wide = float(width[:-1]) / 100 * most if isinstance(width, str) else width
        if wide > most + 0.005:
            raise InputError(
                f"page(): width={words['width']!r} is more than the "
                f"{most:.2f} in between the margins."
            )
        draft.change(width=width)
    if "align" in words:
        draft.change(place=words["align"])


def _font(draft: Around, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    said: dict[str, Any] = {}
    if "name" in words:
        said |= {"font": named(words["name"]), "screen_font": None}
    if "fontsize" in words:
        said |= {"font_size": float(words["fontsize"]), "screen_size": None}
    draft.change(page=replace(draft.says.page, **said))


def _borders(draft: Around, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    draft.change(lines=changed(draft.says.lines, args, words))


def _own_texts(draft: Around, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    """The texts of the package. Those of a table are changed where it is built."""
    if "(continued)" in words["changes"]:
        draft.change(continued=words["changes"]["(continued)"])


def _formats(draft: Around, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    """Who makes the texts reads these words. Here is nothing left to do."""


def _keep(draft: Around, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    if set(words) != {"keep_together"} or not isinstance(words["keep_together"], bool):
        raise InputError(
            "page_breaks(): a great_tables table can only keep its own groups "
            "together: keep_together=True."
        )
    draft.change(blocks=() if words["keep_together"] else None)


Apply = Callable[[Any, tuple[Any, ...], Mapping[str, Any]], None]
EVERY: Mapping[str, Apply] = {
    "title": _title,
    "add_footnote": _add_footnote,
    "page_header": _band("page_header"),
    "page_footer": _band("page_footer"),
    "page": _page,
    "font": _font,
    "replace_text": _own_texts,
    "formats": _formats,
}
"""The steps of every kind of report."""
LINES: Mapping[str, Apply] = {**EVERY, "borders": _borders}
"""The steps of a page with several parts."""
STYLED: Mapping[str, Apply] = {**EVERY, "page_breaks": _keep}
"""The steps of a ``great_tables`` table, which has its own look."""


def begin_with(draft: Around, base: str) -> None:
    """Begin with the look of a theme of this package."""
    if base == "journal":
        _journal(draft)
    elif base == "fda":
        _fda(draft)


SMALL = Style({"size": 8.0}, part="footnote")
"""The notes of "fda". They are never larger than the table."""


def _fda(draft: Around) -> None:
    """The tables of "Standard Safety Tables and Figures: Integrated Guide" 2.0."""
    line = Border(color="#000000")
    draft.blank = False
    draft.change(
        page=replace(
            Page(), font="Arial", font_size=9.0, screen_font=None, screen_size=None
        ),
        lines=dict.fromkeys((*DEFAULT, "groups"), line),
        width="100%",
        numbers="right",
        footnote_place="one page",
        title_in_line="number",
        styles=(
            Style({"align": "left", "bold": True}, part="title"),
            SMALL,
        ),
    )


def _journal(draft: Around) -> None:
    """Start from the look of tables in journal articles."""
    line = Border(color="#000000")
    draft.blank = False
    draft.change(
        page=replace(
            Page(),
            orientation="portrait",
            font="Times New Roman",
            font_size=10.0,
            screen_font=None,
            screen_size=None,
        ),
        lines=dict.fromkeys(DEFAULT, line),
        numbers="bracket",
        footnote_place="table",
        title_in_line=True,
        title_below=True,
        styles=(
            Style({"align": "left", "bold": False}, part="title"),
            Style({"bold": True}, part="title", rows=(1,)),
        ),
    )


def finish(draft: Around) -> Settings:
    """The notes in their order, without the parts that are hidden."""
    hidden = draft.hidden
    changes: dict[str, Any] = {
        # A note that the theme has too stands once, where that of the theme stands.
        "notes": tuple(one for one in draft.notes if one not in draft.theme_notes),
        "short": draft.short,
        "listed": draft.listed,
        "theme_notes": tuple(draft.theme_notes),
    }
    if (size := draft.says.page.font_size) < SMALL.settings["size"]:
        small = replace(SMALL, settings={"size": size})
        changes["styles"] = tuple(
            small if one is SMALL else one for one in draft.says.styles
        )
    if "footnote" in hidden:
        changes |= {"notes": (), "theme_notes": (), "marked": ()}
        changes |= {"short": {}, "listed": {}}
    if "title" in hidden:
        changes["titles"] = ()
    changes |= {name: {} for name in ("page_header", "page_footer") if name in hidden}
    return replace(draft.says, **changes)


def around(
    steps: Sequence[Step], start: Settings, known: Mapping[str, Apply], what: str
) -> Settings:
    """The settings of a report without rows of its own. ``what`` it is, for errors."""
    base, own, rest = in_order(steps)
    draft = Around(start)
    begin_with(draft, base)
    # A theme is for tables and figures. What a figure does not have is left out.
    own = [one for one in own if one.name in known]
    for i, (name, args, words) in enumerate((*own, *rest)):
        draft.of_theme = i < len(own)
        if name not in known or (
            name == "borders" and {"rows", "columns"} & set(words)
        ):
            raise InputError(f"{name}() is for a table, and this is {what}.")
        if name == "add_footnote" and {"rows", "columns"} & set(words):
            raise InputError(
                "add_footnote(): rows= and columns= are for a table of a data frame, "
                f"and this is {what}."
            )
        known[name](draft, args, words)
    if any("decimal_mark" in one.words for one in rest):
        raise InputError(
            "formats(): decimal_mark= is for the numbers of a table, and this is "
            f"{what}. Write its numbers with a comma where you make it."
        )
    if any("dates" in one.words for one in rest):
        raise InputError(
            f"formats(): dates= is for the cells of a table, and this is {what}. Write "
            "its dates as they must print where you make it."
        )
    return finish(draft)
