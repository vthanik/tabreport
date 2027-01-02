"""How high each page of a Word file is, counted from the file alone.

No code of the package is used here, so that a mistake there cannot hide. The heights of
the fonts are those of their files. This is not Word: it shows that the numbers in the
file fit on the paper, with the rules that Word is known to follow.
"""

import io
import re
import zipfile
from math import ceil
from xml.etree import ElementTree

from reportlab.pdfbase.pdfmetrics import stringWidth

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
LINES = {
    "Courier New": 1705 + 615,
    "Arial": 1854 + 434 + 67,
    "Times New Roman": 1825 + 443 + 87,
}
"""Above, below and between the lines, in 1/2048 of the font size."""
FONTS = {
    "Courier New": ("Courier", "Courier-Bold"),
    "Arial": ("Helvetica", "Helvetica-Bold"),
    "Times New Roman": ("Times-Roman", "Times-Bold"),
}


def _get(node, path, name="val", default=None):
    found = node.find("/".join(W + step for step in path.split("/")))
    return default if found is None else found.get(W + name, default)


class WordFile:
    def __init__(self, raw):
        with zipfile.ZipFile(io.BytesIO(raw)) as file:
            self.parts = {
                name: ElementTree.fromstring(file.read(name))
                for name in file.namelist()
                if name.endswith((".xml", ".rels"))
            }
        self.styles = {
            style.get(W + "styleId"): style
            for style in self.parts["word/styles.xml"].iter(W + "style")
        }
        default = self.parts["word/styles.xml"].find(f"{W}docDefaults")
        props = default.find(f"{W}rPrDefault/{W}rPr")
        self.font = props.find(f"{W}rFonts").get(W + "ascii")
        self.size = int(_get(props, "sz")) / 2

    def look(self, name):
        """Font, size and bold of a style of paragraphs."""
        font, size, bold = self.font, self.size, False
        chain = []
        while name:
            chain.append(self.styles[name])
            name = _get(self.styles[name], "basedOn")
        for style in reversed(chain):
            font = _get(style, "rPr/rFonts", "ascii", font)
            size = float(_get(style, "rPr/sz", default=size * 2)) / 2
            bold = bold or style.find(f"{W}rPr/{W}b") is not None
        return font, size, bold

    def paragraph(self, node, room):
        """Its height, if its lines are ``room`` points wide."""
        font, size, bold = self.look(_get(node, "pPr/pStyle"))
        spacing = node.find(f"{W}pPr/{W}spacing")
        after = 0.0
        if spacing is not None:
            after = int(spacing.get(W + "after", 0)) / 20
            if spacing.get(W + "lineRule") == "exact":
                return int(spacing.get(W + "line")) / 20 + after
        rule = node.find(f"{W}pPr/{W}pBdr/{W}bottom")
        if rule is not None:
            after += int(rule.get(W + "space")) + int(rule.get(W + "sz")) / 8
        room -= int(_get(node, "pPr/ind", "left", 0)) / 20
        lines, line = [], []
        for run in node.iter(W + "r"):
            own = run.find(W + "rPr")
            own = ElementTree.Element("none") if own is None else own
            look = (
                _get(own, "rFonts", "ascii", font),
                float(_get(own, "sz", default=size * 2)) / 2,
                own.find(W + "b") is not None or bold,
            )
            for child in run:
                if child.tag == W + "br":
                    lines.append(line)
                    line = []
                elif child.tag == W + "t":
                    line.append((child.text or "", look))
        lines.append(line)
        total, high = 0.0, [_line(font, size)]  # The mark at the end of a paragraph.
        for i, line in enumerate(lines):
            some = high if i == len(lines) - 1 else []
            total += sum(_heights(line, room, _line(font, size), some))
        return total + after

    def table(self, node):
        """The heights of its rows, each with the line above it, and the last line."""
        grid = [int(c.get(W + "w")) / 20 for c in node.iter(W + "gridCol")]
        closing = node.find(f"{W}tblPr/{W}tblBorders/{W}bottom")
        out, heads, before = [], [], 0.0
        for row in node.findall(W + "tr"):
            tops, lows, high, above, below = [0.0], [0.0], 0.0, 0.0, 0.0
            at = int(_get(row, "trPr/gridBefore", default=0))
            for cell in row.findall(W + "tc"):
                props = cell.find(W + "tcPr")
                count = int(_get(props, "gridSpan", default=1))
                wide = sum(grid[at : at + count])
                at += count
                sides = [
                    int(_get(props, f"tcMar/{side}", "w", 115)) / 20
                    for side in ("left", "right")
                ]
                tops.append(int(_get(props, "tcMar/top", "w", 0)) / 20)
                lows.append(int(_get(props, "tcMar/bottom", "w", 0)) / 20)
                room = wide - sum(sides)
                text = sum(self.paragraph(p, room) for p in cell.findall(W + "p"))
                high = max(high, text)
                above = max(above, _thick(props.find(f"{W}tcBorders/{W}top")))
                below = max(below, _thick(props.find(f"{W}tcBorders/{W}bottom")))
            least = int(_get(row, "trPr/trHeight", default=0)) / 20
            out.append(max(high, least) + max(tops) + max(lows) + max(above, before))
            heads.append(row.find(f"{W}trPr/{W}tblHeader") is not None)
            before = below
        return out, heads, max(before, _thick(closing))

    def blocks(self, root, room):
        """A header or footer. Word adds a line to one that ends with a table."""
        if root is None:
            return 0.0
        high = 0.0
        for node in root:
            if node.tag == W + "tbl":
                rows, _, last = self.table(node)
                high += sum(rows) + last
            else:
                high += self.paragraph(node, room)
        if root[-1].tag == W + "tbl":
            high += _line(self.font, self.size)
        return high

    def pages(self):
        """For each page: its room, its height, and its table."""
        body = self.parts["word/document.xml"].find(W + "body")
        links = {
            one.get("Id"): one.get("Target")
            for one in self.parts["word/_rels/document.xml.rels"]
        }
        sections, now = [], []
        for node in body:
            if node.tag == W + "sectPr":
                sections.append((now, node))
                break
            now.append(node)
            end = node.find(f"{W}pPr/{W}sectPr")
            if end is not None:
                sections.append((now, end))
                now = []
        out = []
        for nodes, says in sections:
            size, margins = says.find(W + "pgSz"), says.find(W + "pgMar")
            margin = {k.rpartition("}")[2]: int(v) / 20 for k, v in margins.items()}
            room = int(size.get(W + "w")) / 20 - margin["left"] - margin["right"]
            edges = {}
            for kind in ("header", "footer"):
                link = says.find(f"{W}{kind}Reference")
                name = None if link is None else f"word/{links[link.get(R + 'id')]}"
                edges[kind] = self.blocks(self.parts.get(name), room)
            top = max(margin["top"], margin["header"] + edges["header"])
            low = max(margin["bottom"], margin["footer"] + edges["footer"])
            free = int(size.get(W + "h")) / 20 - top - low
            high, table = 0.0, None
            for node in nodes:
                if node.tag == W + "tbl":
                    rows, _, last = self.table(node)
                    high, table = high + sum(rows) + last, node
                    continue
                if node.find(f"{W}pPr/{W}pageBreakBefore") is not None:
                    out.append((free, high, table))
                    high, table = 0.0, None
                high += self.paragraph(node, room)
            out.append((free, high, table))
        return out


def rows_of(table):
    """The texts of the rows below the column headers."""
    out = []
    for row in table.findall(W + "tr"):
        if row.find(f"{W}trPr/{W}tblHeader") is None:
            cells = ("".join(_texts(cell)) for cell in row.findall(W + "tc"))
            out.append([re.sub(r"\s+", " ", cell).strip() for cell in cells])
    return out


def _texts(cell):
    for node in cell.iter():
        if node.tag == W + "t":
            yield node.text or ""
        elif node.tag == W + "br":
            yield " "


def _thick(border):
    if border is None or border.get(W + "val") == "nil":
        return 0.0
    lines = 3 if border.get(W + "val") == "double" else 1
    return int(border.get(W + "sz")) / 8 * lines


def _line(font, size):
    """In Word the height of a line is a whole number of 1/20 pt."""
    return ceil(LINES[font] / 2048 * size * 20 - 1e-6) / 20


def _heights(line, room, empty, last):
    """The height of each line that a text is broken into, only at spaces."""
    words = []
    for text, (font, size, bold) in line:
        for part in re.findall(r" +|[^ ]+", text):
            wide = stringWidth(part, FONTS[font][bold], size)
            new = part[0] == " " or not words or words[-1][0][0] == " "
            if new:
                words.append((part, wide, _line(font, size)))
            else:
                old = words.pop()
                high = max(old[2], _line(font, size))
                words.append((old[0] + part, old[1] + wide, high))
    out, at, gap, high = [], 0.0, 0.0, 0.0
    for part, wide, tall in words:
        if part[0] == " ":
            gap, high = wide, max(high, tall)
            continue
        if at and at + gap + wide > room - 0.01:
            out.append(high)
            at, gap, high = 0.0, 0.0, 0.0
        at, gap, high = at + gap + wide, 0.0, max(high, tall)
        while at > room:  # A word that is longer than the line.
            out.append(high)
            at -= room
    out.append(max(high, *last, 0.0) or empty)
    return out
