"""HTML as a tree, made to read tables that other programs wrote."""

from __future__ import annotations

import re
from collections.abc import Iterator
from html.parser import HTMLParser

_EMPTY = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta"}
_EMPTY |= {"param", "source", "track", "wbr"}
_CELLS = {"td", "th", "caption"}
_AROUND = {"tr", "tbody", "thead", "tfoot", "table"}


class Node:
    """One element. ``children`` holds elements and text."""

    __slots__ = ("attributes", "children", "parent", "tag")

    def __init__(self, tag: str, attributes: dict[str, str], parent: Node | None):
        self.tag = tag
        self.attributes = attributes
        self.parent = parent
        self.children: list[Node | str] = []

    def get(self, name: str) -> str:
        return self.attributes.get(name, "")

    @property
    def classes(self) -> set[str]:
        return set(self.get("class").split())

    def elements(self, *tags: str) -> list[Node]:
        """The children that are elements, of all kinds or some."""
        nodes = (child for child in self.children if isinstance(child, Node))
        return [node for node in nodes if not tags or node.tag in tags]

    def walk(self) -> Iterator[Node]:
        """This element and all inside it."""
        yield self
        for child in self.elements():
            yield from child.walk()

    def text(self) -> str:
        return "".join(c if isinstance(c, str) else c.text() for c in self.children)


class _Builder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = self.at = Node("", {}, None)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        # Tags that end by themselves where the next one begins.
        ends = {"p": {"p"}, "li": {"li"}, "tr": {"tr", *_CELLS}, "td": _CELLS}
        ends |= {"th": _CELLS, "tbody": {"thead", "tbody"}, "tfoot": {"thead", "tbody"}}
        if self.at.tag in ends.get(tag, ()):
            self._close(self.at.tag)
        node = Node(tag, {name: value or "" for name, value in attrs}, self.at)
        self.at.children.append(node)
        if tag not in _EMPTY:
            self.at = node

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in _EMPTY:
            self._close(tag)

    def handle_endtag(self, tag: str) -> None:
        self._close(tag)

    def _close(self, tag: str) -> None:
        node: Node | None = self.at
        while node is not None and node.tag != tag:
            # A stray end inside a cell ends nothing outside it.
            if node.tag in _CELLS and tag not in _AROUND:
                return
            node = node.parent
        if node is not None and node.parent is not None:
            self.at = node.parent

    def handle_data(self, data: str) -> None:
        self.at.children.append(data)


def read(html: str) -> Node:
    """The tree. A drawing stays as it was written, in ``attributes["svg"]``.

    The parser would write the names in it in small letters, and those in SVG are
    not all small.
    """
    drawings: list[str] = []

    def keep(found: re.Match[str]) -> str:
        drawings.append(found[0])
        start = found[0][4 : found[0].index(">")].rstrip("/")
        return f'<svg data-at="{len(drawings) - 1}"{start}></svg>'

    inner = r"(?:(?!</?svg\b).)*"
    svg = rf"(?is)<svg\b{inner}(?:<svg\b{inner}</svg>{inner})*</svg>"
    builder = _Builder()
    builder.feed(re.sub(svg, keep, html))
    builder.close()
    for node in builder.root.walk():
        if node.tag == "svg" and node.get("data-at"):
            node.attributes["svg"] = drawings[int(node.get("data-at"))]
    return builder.root
