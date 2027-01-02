"""Line numbers up on their decimal mark, with spaces that do not break.

A cell is split into its numbers and the text between them. The cells of a
column that share the most numbers decide where each number stands; every other
cell puts its first number under theirs.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Hashable, Mapping, Sequence
from dataclasses import dataclass

from ._text import swapped

NBSP = "\u00a0"
MARKERS = frozenset({"NR", "NE", "NC", "ND", "BLQ"})
"""Texts that stand for a number and are never split."""

_NUMBER = re.compile(
    r"[<>=]?(?:(?<![0-9])[-+\u2212]?)"
    r"(?:(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]*)?|\.[0-9]+)"
)
_PARTS = re.compile(
    r"([<>=]?[-+\u2212]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)?)(?:(\.)([0-9]*))?"
)

_OPEN_END = re.compile(
    rf"(?:[,;]|[ {NBSP}]to)[ {NBSP}]*(?:{'|'.join(sorted(MARKERS))})[)\]]"
)
"""The end of an interval without an upper limit, such as "(19.00, NE)"."""

_OTHER = re.compile(r"[0-9],(?![0-9]{3}(?![0-9]))[0-9]")
"""A text with the other mark, such as "1,5" in a column with points."""

Measure = Callable[[str], int]


@dataclass(slots=True)
class _Number:
    whole: str
    mark: str
    decimals: str


@dataclass(slots=True)
class _Split:
    numbers: list[_Number]
    between: tuple[str, ...]
    raw: list[str]

    @property
    def key(self) -> tuple[str, ...]:
        return self.between


@dataclass(slots=True)
class _Shape:
    key: tuple[str, ...]
    whole: list[int]
    decimals: list[int]
    marked: list[bool]
    loose: bool = False
    """The numbers behind the first one get no spaces, because they never line up."""


def align(
    values: Sequence[str],
    sections: Sequence[int],
    measure: Measure,
    mark: str | None = None,
    kinds: Sequence[Hashable] | None = None,
) -> list[str]:
    """Pad ``values`` so that their numbers line up.

    ``sections`` numbers the block of rows each value is in. Every block lines
    up on its own, and the first numbers of all blocks line up together.
    ``kinds`` says what each value is. Two blocks of the same kind share one place for
    their brackets, unless their first numbers have other decimals: "4.25 (0.425)"
    would push the bracket of "140 (3.2)" away from its number.
    Of numbers with significant figures, such as "0.976 (0.0961)" and "138 (30.5)", only
    the first ones line up: the points of the others stand nowhere in one line.
    ``measure`` gives the width of a text in spaces. ``mark`` is the decimal mark;
    without it, the texts decide.
    """
    if any("\n" in v for v in values):
        return _align_lines(values, sections, measure, mark, kinds)
    texts = [re.sub(rf"[ {NBSP}]+", " ", v) for v in values]
    texts = [re.sub(r"([(\[]) ", r"\1", t).strip() for t in texts]
    comma = mark == "," if mark else decimal_comma(texts)
    if comma:
        texts = [*map(swapped, texts)]
    splits = [_split(t) for t in texts]
    floor = max((measure(s.numbers[0].whole) for s in splits if s.numbers), default=0)
    out = [""] * len(texts)
    blocks: dict[int, list[int]] = {}
    for i, block in enumerate(sections):
        blocks.setdefault(block, []).append(i)
    shapes = {
        block: _shape([splits[i] for i in rows], floor, measure)
        for block, rows in blocks.items()
    }
    if kinds is not None:
        _share(shapes, {block: kinds[rows[0]] for block, rows in blocks.items()})
    _loosen(splits, kinds or [""] * len(splits), [shapes[one] for one in sections])
    for block, rows in blocks.items():
        for i in rows:
            out[i] = _render(splits[i], shapes[block], measure)
    # A space for padding counts as one, though in some fonts it is a bit narrower.
    widths = [t.count(NBSP) + measure(t.replace(NBSP, "")) for t in out]
    widest = max(widths, default=0)
    out = [t + NBSP * (widest - w) for t, w in zip(out, widths, strict=True)]
    out = _trim(out)
    return [*map(swapped, out)] if comma else out


def _align_lines(
    values: Sequence[str],
    sections: Sequence[int],
    measure: Measure,
    mark: str | None,
    kinds: Sequence[Hashable] | None,
) -> list[str]:
    lines = [v.replace("\r\n", "\n").split("\n") for v in values]
    flat = [line for own in lines for line in own]
    where = [s for own, s in zip(lines, sections, strict=True) for _ in own]
    if kinds is not None:
        kinds = [k for own, k in zip(lines, kinds, strict=True) for _ in own]
    done = iter(align(flat, where, measure, mark, kinds))
    return ["\n".join(next(done) for _ in own) for own in lines]


def decimal_comma(texts: Sequence[str]) -> bool:
    """Is the comma the decimal mark of these texts?"""

    def decimal(mark: str) -> bool:
        pattern = re.compile(rf"[0-9]{mark}(?![0-9]{{3}}(?![0-9]))[0-9]")
        return any(pattern.search(t) for t in texts)

    return decimal(",") and not decimal(r"\.")


def _split(text: str) -> _Split:
    exponent = re.search(r"[0-9][eE][+-]?[0-9]", text)
    if text in MARKERS or exponent or _OTHER.search(text):
        return _Split([], (text,), [])
    found = list(_NUMBER.finditer(text))
    # The 8 of "Week 8" is part of a name.
    if not found or re.search(rf"[^\W\d_][ {NBSP}]?$", text[: found[0].start()]):
        return _Split([], (text,), [])
    between, at = [], 0
    for one in found:
        between.append(text[at : one.start()])
        at = one.end()
    between.append(text[at:])
    if "." in between[1:-1]:  # 10.0.0.1 is an address or a version
        return _Split([], (text,), [])
    numbers = []
    for one in found:
        parts = _PARTS.fullmatch(one[0])
        assert parts is not None
        numbers.append(_Number(parts[1], parts[2] or "", parts[3] or ""))
    alone = len(numbers) == 1 and not _OPEN_END.match(between[1])
    if alone and between[0] in ("(", "["):
        numbers[0].whole = between[0] + numbers[0].whole
        between[0] = ""
    return _Split(numbers, tuple(between), [one[0] for one in found])


def _shape(splits: Sequence[_Split], floor: int, measure: Measure) -> _Shape | None:
    counts = Counter(s.key for s in splits if s.numbers)
    if not counts:
        return None
    # max() keeps the first of equals, as R's order() does.
    key = max(counts, key=lambda k: (len(k), counts[k]))
    count = len(key) - 1
    shape = _Shape(key, [0] * count, [0] * count, [False] * count)
    for split in splits:
        own = split.numbers if split.key == key else split.numbers[:1]
        for k, number in enumerate(own):
            shape.whole[k] = max(shape.whole[k], measure(number.whole))
            if number.mark:
                shape.marked[k] = True
                shape.decimals[k] = max(shape.decimals[k], measure(number.decimals))
    shape.whole[0] = max(shape.whole[0], floor)
    return shape


def _share(shapes: dict[int, _Shape | None], kinds: Mapping[int, Hashable]) -> None:
    """Give the blocks that can stand below each other the same places."""
    alike: dict[Hashable, list[_Shape]] = {}
    for block, shape in shapes.items():
        if shape is not None:
            key = (kinds[block], shape.key, shape.decimals[0])
            alike.setdefault(key, []).append(shape)
    for same in alike.values():
        for k in range(len(same[0].whole)):
            whole = max(shape.whole[k] for shape in same)
            decimals = max(shape.decimals[k] for shape in same)
            marked = any(shape.marked[k] for shape in same)
            for shape in same:
                shape.whole[k], shape.decimals[k] = whole, decimals
                shape.marked[k] = marked


def _loosen(
    splits: Sequence[_Split],
    kinds: Sequence[Hashable],
    shapes: Sequence[_Shape | None],
) -> None:
    """Find the cells whose numbers behind the first one get no spaces.

    They have significant figures, or they are the short form of other cells of their
    kind: "0/3" looks the same in a section of its own and beside "4/12 (33.3)".
    """
    alike: dict[tuple[Hashable, tuple[str, ...]], list[int]] = {}
    for i, split in enumerate(splits):
        alike.setdefault((kinds[i], split.key), []).append(i)
    for (kind, key), rows in alike.items():
        inside = key[0].endswith(("(", "["))
        behind = [splits[i].numbers[0 if inside else 1 :] for i in rows]
        short = any(
            own == kind and len(one) > len(key) and one[: len(key) - 1] == key[:-1]
            for own, one in alike
        )
        if short or any(map(_significant, zip(*behind, strict=True))):
            for shape in (shapes[i] for i in rows):
                if shape is not None and shape.key == key:
                    shape.loose = True


def _significant(numbers: Sequence[_Number]) -> bool:
    """Do their decimals differ, while the digits that count are equally many?"""
    texts = [one.whole + one.decimals for one in numbers if one.decimals]
    digits = {len(re.sub(r"\D", "", text).lstrip("0")) for text in texts}
    decimals = {len(one.decimals) for one in numbers if one.decimals}
    return len(decimals) > 1 and len(digits) == 1 and max(digits) > 1


def _slot(number: _Number, k: int, shape: _Shape, measure: Measure) -> str:
    text = NBSP * (shape.whole[k] - measure(number.whole)) + number.whole
    if not shape.marked[k]:
        return text
    if not number.mark:
        return text + NBSP * (1 + shape.decimals[k])
    pad = shape.decimals[k] - measure(number.decimals)
    return text + number.mark + number.decimals + NBSP * pad


def _render(split: _Split, shape: _Shape | None, measure: Measure) -> str:
    if not split.numbers or shape is None:
        return split.between[0]
    count = len(split.numbers)
    close = ""
    after = split.between[1]
    if count == 1 and after[:1] in ("]", ")"):
        close, after = after, ""
    if split.key == shape.key and not close:
        out, later = split.between[0], ""
        for k, number in enumerate(split.numbers):
            loose = shape.loose and (k > 0 or out.endswith(("(", "[")))
            slot = split.raw[k] if loose else _slot(number, k, shape, measure)
            slot, later = slot + later, ""
            if split.between[k + 1] == "/":  # "3/10" stays in one piece
                bare = slot.rstrip(NBSP)
                slot, later = bare, slot[len(bare) :]
            out += _before_comma(slot, split.between[k + 1], False)
        return out
    rest = after + "".join(
        raw + text for raw, text in zip(split.raw[1:], split.between[2:], strict=True)
    )
    first = split.numbers[0]
    slot = _slot(first, 0, shape, measure)
    if rest[:1] == "/":  # "3/10" stays in one piece
        bare = slot.rstrip(NBSP)
        return split.between[0] + bare + rest + slot[len(bare) :]
    out = split.between[0] + _before_comma(slot, rest, True)
    if close:
        bare = out.rstrip(NBSP)
        out = bare + close + out[len(bare) :]
    return out


def _before_comma(slot: str, rest: str, after_space: bool) -> str:
    """Put a comma or a closing bracket right after its number.

    The padding goes behind it.
    """
    closed = re.match(r"%?[)\]]", rest)
    if closed:
        bare = slot.rstrip(NBSP)
        return bare + closed[0] + slot[len(bare) :] + rest[closed.end() :]
    if rest[:1] not in (",", ";"):
        return slot + rest
    bare = slot.rstrip(NBSP)
    gap = slot[len(bare) :]
    if not after_space:
        return bare + rest + gap
    lead = re.match(rf"[,;][ {NBSP}]*", rest)
    assert lead is not None
    return bare + lead[0] + gap + rest[lead.end() :]


def _trim(texts: list[str]) -> list[str]:
    """Take away one space on each side that every cell has."""
    if any(len(t) <= 1 for t in texts):
        return texts
    if all(t[0] == NBSP for t in texts):
        texts = [t[1:] for t in texts]
    if any(len(t) <= 1 for t in texts):
        return texts
    if all(t[-1] == NBSP for t in texts):
        texts = [t[:-1] for t in texts]
    return texts
