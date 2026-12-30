"""Put the finished table into a Word document that is open in ``python-docx``.

The document brings all that is needed, so this package does not ask for
``python-docx`` when you install it.
"""

from __future__ import annotations

import io
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any

from ._errors import InputError
from ._formats.docx import NAMES, TIGHT, fragment
from ._model import Page, Table

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_P, _TBL, _SECTION = f"{_W}p", f"{_W}tbl", f"{_W}sectPr"


def insert(
    document: Any, at: Any, page: Page, make: Callable[[Page], Sequence[Table]]
) -> None:
    """``make`` gives the tables for the page where they will stand."""
    body = getattr(getattr(document, "element", None), "body", None)
    if body is None or not hasattr(document, "part"):
        raise InputError(
            "to_docx() needs a document of python-docx, not a "
            f"{type(document).__name__}: docx.Document('article.docx')."
        )
    from docx.oxml import parse_xml

    marker = _marked(body, at) if isinstance(at, str) else None
    ahead = (
        marker if marker is not None else _last(body) if at is None else _own(at, body)
    )
    tables = make(_fitted(page, _section(body, ahead, marker is None)))

    def attach(data: bytes) -> str:
        return str(document.part.get_or_add_image(io.BytesIO(data))[0])

    made = fragment(tables, attach, document.part.next_id)
    new = [*parse_xml(f"<w:body {NAMES}>{made}</w:body>")]
    if marker is not None:
        for one in new:
            marker.addprevious(one)
        _clear(marker)
    elif ahead is None:
        for one in reversed(new):
            body.insert(0, one)
    else:
        for one in reversed(new):
            ahead.addnext(one)
    # Two tables that touch are one table in Word, a table is never the last thing, and
    # text needs some room below it.
    empty = f"<w:p {NAMES}><w:pPr>{TIGHT}</w:pPr></w:p>"
    before, after = new[0].getprevious(), new[-1].getnext()
    if before is not None and before.tag == _TBL:
        new[0].addprevious(parse_xml(empty))
    if after is None or after.tag != _P or len(after) > (after.pPr is not None):
        new[-1].addnext(parse_xml(empty))


def _text(paragraph: Any) -> str:
    return "".join(one.text or "" for one in paragraph.iter(f"{_W}t"))


def _marked(body: Any, at: str) -> Any:
    """The one paragraph that holds this text and nothing else."""
    if not at.strip():
        raise InputError("to_docx(): at= is an empty text.")
    texts = [(one, _text(one)) for one in body.iter(_P)]
    found = [one for one, text in texts if text.strip() == at.strip()]
    if len(found) == 1:
        if found[0].getparent() is not body:
            raise InputError(
                f"to_docx(): {at!r} stands inside a table or a text box. Give it a "
                "paragraph of its own in the text."
            )
        return found[0]
    if found:
        raise InputError(
            f"to_docx(): {len(found)} paragraphs hold {at!r}. Give each table a mark "
            "of its own, such as '[Table 2]'."
        )
    longer = next((text for _, text in texts if at.strip() in text), None)
    if longer is not None:
        raise InputError(
            f"to_docx(): {at!r} is part of a longer paragraph: "
            f"{longer.strip()[:60]!r}. The table replaces the whole paragraph, so put "
            "the mark on a line of its own."
        )
    raise InputError(f"to_docx(): no paragraph of the document holds {at!r}.")


def _own(at: Any, body: Any) -> Any:
    """The XML of a paragraph, or of a table, of this document."""
    own = getattr(at, "_element", None)
    if own is None:
        raise InputError(
            f"to_docx(): at= is a {type(at).__name__}. Name the text of a paragraph, "
            "such as '[Table 1]', or give a paragraph of the document."
        )
    if own.getparent() is not body:
        raise InputError(
            "to_docx(): at= is not a paragraph in the text of this document."
        )
    return own


def _last(body: Any) -> Any:
    """The last thing in the text. ``None`` if there is nothing."""
    return next((one for one in reversed(body) if one.tag != _SECTION), None)


def _section(body: Any, ahead: Any, behind: bool) -> Any:
    """What says how large the paper is. It stands at the end of its section."""
    parts = [*body]
    start = 0 if ahead is None else parts.index(ahead) + behind
    for one in parts[start:]:
        found = one if one.tag == _SECTION else one.find(f"{_W}pPr/{_SECTION}")
        if found is not None:
            return found
    return None


def _fitted(page: Page, section: Any) -> Page:
    """The same look, on the paper of the document."""
    size = section.find(f"{_W}pgSz") if section is not None else None
    edge = section.find(f"{_W}pgMar") if section is not None else None
    if size is None or edge is None:
        return replace(page, orientation="portrait")

    def inches(of: Any, name: str) -> float:
        return float(of.get(f"{_W}{name}", 0)) / 1440

    top, right, bottom, left = (
        abs(inches(edge, side)) for side in ("top", "right", "bottom", "left")
    )
    left += inches(edge, "gutter")
    paper = inches(size, "w"), inches(size, "h")
    columns = section.find(f"{_W}cols")
    count = int(columns.get(f"{_W}num", 1)) if columns is not None else 1
    if count > 1:  # As wide as one column of the text.
        gap = float(columns.get(f"{_W}space", 720)) / 1440
        room = paper[0] - left - right
        right += room - (room - gap * (count - 1)) / count
    return replace(page, paper=paper, margins=(top, right, bottom, left))


def _clear(marker: Any) -> None:
    """Take the mark away. A paragraph that ends a section stays, without its text."""
    if marker.find(f"{_W}pPr/{_SECTION}") is None:
        marker.getparent().remove(marker)
        return
    for one in [*marker]:
        if one.tag != f"{_W}pPr":
            marker.remove(one)
