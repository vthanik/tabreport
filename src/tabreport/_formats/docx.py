"""Write the finished table as a Word file.

Word breaks the pages, except for those that begin with what stands once in a group.
"""

from __future__ import annotations

import io
import re
import zipfile
from collections.abc import Callable, Sequence
from dataclasses import replace
from importlib.resources import files
from itertools import chain, pairwise
from xml.sax.saxutils import escape, quoteattr

from .._measure import FAMILIES, generic
from .._model import (
    Band,
    Border,
    Cell,
    Image,
    Line,
    Look,
    Page,
    Piece,
    Row,
    Strip,
    Table,
    Text,
)
from . import (
    OWN,
    above,
    beyond,
    entries,
    field_code,
    fields,
    least,
    reports,
    tail,
    turned,
    under,
)
from .word_pages import parts as pages_of

_XML = '<?xml version="1.0" encoding="UTF-8"?>\n'
_OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
NAMES = " ".join(
    f'xmlns:{key}="{url}"'
    for key, url in (
        ("w", "http://schemas.openxmlformats.org/wordprocessingml/2006/main"),
        ("m", f"{_OFFICE}/math"),
        ("r", f"{_OFFICE}/relationships"),
        ("o", "urn:schemas-microsoft-com:office:office"),
        ("v", "urn:schemas-microsoft-com:vml"),
        ("w10", "urn:schemas-microsoft-com:office:word"),
        ("a", "http://schemas.openxmlformats.org/drawingml/2006/main"),
        ("pic", "http://schemas.openxmlformats.org/drawingml/2006/picture"),
        (
            "wp",
            "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
        ),
    )
)
_FACES = {
    "mono": ("02070309020205020404", "modern", "fixed", "E0002AFF", "C0007843"),
    "serif": ("02020603050405020304", "roman", "variable", "E0002EFF", "C000785B"),
    "sans": ("020B0604020202020204", "swiss", "variable", "E0002AFF", "C000247B"),
}
_BORDER = {
    "solid": "single",
    "dashed": "dashed",
    "dotted": "dotted",
    "double": "double",
    "dashdot": "dotDash",
}
_VALIGN = {"top": "top", "middle": "center", "bottom": "bottom"}

# Word wants a paragraph after a table. This one is only 1 pt high.
_THIN = '<w:p><w:pPr><w:spacing w:line="20" w:lineRule="exact"/></w:pPr></w:p>'
# Between two tables of one section, on top of the page of the second one.
_NEXT = _THIN.replace("<w:pPr>", "<w:pPr><w:pageBreakBefore/>")
# The order Word asks for inside <w:rPr>.
_ORDER = ("rStyle", "rFonts", "b", "i", "strike", "color", "sz", "szCs", "u", "shd")
_NOT = {"bold": "b", "italic": "i", "strike": "strike", "underline": "u"}
_TURN = {90: "btLr", 270: "tbRl"}
_EMU = 12700
"""Units of a picture's size in one point."""


def render(tables: Sequence[Table]) -> bytes:
    writer = _Writer(tables)
    table = tables[0]
    document = writer.document()
    parts: dict[str, str | bytes] = {
        "[Content_Types].xml": "",
        "_rels/.rels": _root_links(),
        "docProps/app.xml": _app(),
        "docProps/core.xml": _core(table),
        "word/document.xml": document,
        "word/_rels/document.xml.rels": writer.link_part(),
        "word/fontTable.xml": _font_table(writer.pages),
        "word/settings.xml": _settings(),
        "word/styles.xml": _styles(writer.pages),
        "word/theme/theme1.xml": files("tabreport")
        .joinpath("_data/theme1.xml")
        .read_text("utf-8"),
        "word/webSettings.xml": (
            f"{_XML}<w:webSettings {NAMES}><w:allowPNG/>"
            "<w:doNotSaveAsSingleFile/></w:webSettings>"
        ),
    }
    for name, one in writer.edges.items():
        writer.use(one)
        links: list[tuple[str, str, str]] = []
        writer.current = links
        made = writer.header() if name.startswith("header") else writer.footer()
        parts[f"word/{name}.xml"] = made
        if links:
            parts[f"word/_rels/{name}.xml.rels"] = _links(links)
    parts |= {name: data for data, name in writer.media.items()}
    parts["[Content_Types].xml"] = _content_types(
        [*writer.edges],
        sorted({name.rpartition(".")[2] for name in writer.media.values()}),
    )
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in parts.items():
            # A fixed date, so that the same table gives the same file.
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            raw = content if isinstance(content, bytes) else content.encode("utf-8")
            archive.writestr(entry, raw)
    return out.getvalue()


def fragment(
    tables: Sequence[Table],
    attach: Callable[[bytes], str] | None = None,
    first: int = 1,
) -> str:
    """The tables alone, to stand in another Word file.

    ``attach`` puts a picture into that file and gives its name there. ``first`` is the
    first number that is free for a picture.

    They bring their own font, because that file has none of our styles, and the
    notes stand under the table and not at the bottom of the page.
    """
    writer = _Writer(tables, embedded=True)
    writer.attach, writer.pictures = attach, first - 1
    parts = []
    for table in tables:
        writer.use(table)
        parts.append(writer.one())
    # What the other file says about its own tables does not count for these.
    return re.sub(
        r"(?:<w:tblBorders>(.*?)</w:tblBorders>)?"
        r'<w:tblLayout w:type="fixed"/>(<w:tblCellMar>.*?</w:tblCellMar>)?',
        lambda found: _ALONE.replace(_NO_BOTTOM, found[1] or _NO_BOTTOM).format(
            found[2] or _MARGINS
        ),
        writer.empty.join(parts),
    )


_MARGINS = (
    '<w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="108" w:type="dxa"/>'
    '<w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar>'
)
_QUOTE = {'"': "&quot;"}
_NO_BOTTOM = '<w:bottom w:val="nil"/>'
_ALONE = (
    "<w:tblBorders>"
    + "".join(
        f'<w:{side} w:val="nil"/>'
        for side in ("top", "left", "bottom", "right", "insideH", "insideV")
    )
    + '</w:tblBorders><w:tblLayout w:type="fixed"/>{}<w:tblLook w:val="0000"/>'
)
TIGHT = '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'


class _Writer:
    def __init__(self, tables: Sequence[Table], embedded: bool = False) -> None:
        self.tables = tables
        self.embedded = embedded
        self.tight = TIGHT if embedded else ""
        self.pages = list(
            dict.fromkeys(
                (t.page.font, t.page.font_size) for table in tables for t in table.every
            )
        )
        """The fonts of the tables. The first is that of the file."""
        self.links: list[tuple[str, str, str]] = [
            ("styles", "styles.xml", ""),
            ("settings", "settings.xml", ""),
            ("theme", "theme/theme1.xml", ""),
            ("fontTable", "fontTable.xml", ""),
            ("webSettings", "webSettings.xml", ""),
        ]
        groups = [] if embedded else reports(tables)
        self.numbers = {id(t): i for i, some in enumerate(groups, 1) for t in some}
        """Which report of the file each table belongs to, and how many it has."""
        self.sizes = {i: len(some) for i, some in enumerate(groups, 1)}
        self.edges: dict[str, Table] = {}
        """The headers and footers of the paper, each with a table that has it."""
        self.names: dict[tuple[object, ...], str] = {}
        for kind in () if embedded else ("header", "footer"):
            keys = [self.edge(table, kind) for table in tables]
            # A section without one would take the one before it, so if any table has
            # one, the others get an empty one.
            if any(any(key[2:4]) for key in keys):
                for key, table in zip(keys, tables, strict=True):
                    if key not in self.names:
                        count = sum(name.startswith(kind) for name in self.edges)
                        self.names[key] = f"{kind}{count + 1}"
                        self.edges[self.names[key]] = table
        self.links += [(n[:6], f"{n}.xml", "") for n in self.edges]
        self.use(tables[0])
        self.current = self.links
        self.media: dict[bytes, str] = {}
        """The file of each picture."""
        self.entries = {} if embedded else entries(tables)
        self.mark = ""
        """For a list of tables. It stands in front of the next text."""
        self.pictures = 0
        self.low = ""
        """What ends a header or footer if we end the pages. Without it, Word adds an
        empty line as high as a row behind its last table, and has less room."""
        self.hide = ""
        """What a cell below the last row says to have no line."""
        self.attach: Callable[[bytes], str] | None = None

    def edge(self, table: Table, kind: str) -> tuple[object, ...]:
        """All that a header or footer needs, with the report if it counts its pages."""
        own = fields(table) & {*OWN}
        return *_edge(table, kind), self.numbers[id(table)] if own else 0

    def use(self, table: Table) -> None:
        self.table = table
        self.widths = [b - a for a, b in pairwise((0, *table.edges))]
        self.style = self.pages.index((table.page.font, table.page.font_size))
        # Another file has a page that we do not know, so there all rows are equal.
        lines = above(table) if table.widths and not self.embedded else []
        wider = [*filter(None, (beyond(table, line) for line in lines))]
        self.grid: list[int] = []
        """Where the columns of the titles and of the table begin and end, if a title is
        wider than the table. Then each row says how much of this it leaves empty."""
        if wider:
            # No column that all rows leave empty: Word then moves the table.
            own = (table.start + edge for edge in (0, *table.edges))
            self.grid = sorted({*own, *chain(*wider)})

    @property
    def own(self) -> dict[str, str]:
        """The font of the table, which another file does not know."""
        page = self.table.page
        look = Look(font=page.font, size=page.font_size)
        return _props(look) if self.embedded else {}

    @property
    def empty(self) -> str:
        if not self.embedded:
            return "<w:p/>"
        return f"<w:p><w:pPr>{TIGHT}{self.indent(0)}{_run(self.own)}</w:pPr></w:p>"

    def gap(self, head: bool) -> str:
        """An empty line above the rows. In a text, it holds the titles to them."""
        keep = "<w:pPr><w:keepNext/>" if head and self.embedded else "<w:pPr>"
        return self.empty.replace("<w:pPr>", keep)

    def indent(self, left: int) -> str:
        first = ' w:firstLine="0"' * self.embedded
        right = ' w:right="0"' * self.embedded
        some = left or self.embedded
        return f'<w:ind w:left="{left}"{right}{first}/>' if some else ""

    # ---- parts --------------------------------------------------------------

    def document(self) -> str:
        parts: list[str] = []
        section = end = ""
        for table in self.tables:
            self.use(table)
            number = self.numbers[id(table)]
            own = bool(fields(table) & {*OWN})
            # The end of a section stands in the paragraph after its table.
            if parts:
                done = "" if table.goes_on else end
                thin = _THIN.replace("</w:pPr>", f"{section}</w:pPr>{done}")
                parts.append(thin)
            if own and not (parts and table.goes_on):
                self.mark = _bookmark(f"table_{number}", 2 * number)
            parts.append(self.in_pages(table))
            section = self.section(table.page)
            end = ""
            if own and self.sizes[number] > 1:
                end = _bookmark(f"table_{number}_end", 2 * number + 1)
        # Without a line after the last table, Word adds one as high as a row.
        parts += [_THIN.replace("</w:pPr>", f"</w:pPr>{end}"), section]
        return (
            f"{_XML}<w:document {NAMES}><w:body>{''.join(parts)}</w:body></w:document>"
        )

    def in_pages(self, table: Table) -> str:
        """One table, or one for each page if the pages repeat a label or a value."""
        has = {name[:6] for name in self.edges}
        pages = pages_of(table, "header" in has, "footer" in has)
        if entry := self.entries.get(id(table)):
            self.entries[id(pages[0])] = entry  # Taken out again at once, in `one`.
        if len(pages) > 1:
            self.low = _THIN
        out = []
        for page in pages:
            self.use(page)
            out.append(self.one())
        self.use(table)
        return self.styled(_NEXT).join(out)

    def one(self) -> str:
        table = self.table
        # A page is gone after this, and a later one can get its ``id``.
        if entry := self.entries.pop(id(table), None):
            self.mark += _entry(*entry)
        if table.strips:
            return self.several(table)
        widths = [b - a for a, b in pairwise(self.grid)] or self.widths
        place = f'<w:jc w:val="{self.table.place}"/>'
        if self.grid:
            place = f'<w:jc w:val="left"/><w:tblInd w:w="{self.grid[0]}" w:type="dxa"/>'
        grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
        rows = [
            self.row(line, header=True) if isinstance(line, Row) else self.title(line)
            for line in above(table, table.panel > 0)
        ]
        header = (row for row in table.header if row.kind != "section")
        rows += [self.row(row, header=True) for row in header]
        end = len(table.body) - table.foot
        rows += [self.row(row, header=False) for row in table.body[:end]]
        # A line of the whole table stands at the end of each page in Word. Below the
        # notes it would be a second one, so they hide it.
        line, self.hide = "", ""
        if closing := table.closing:
            line = f'<w:bottom w:space="0" {_border(closing)}/>'
            line, self.hide = f"<w:tblBorders>{line}</w:tblBorders>", _NO_BOTTOM
        rows += [self.row(row, header=False) for row in table.body[end:]]
        if self.embedded:
            rows += [self.title(note, head=False) for note in table.notes]
        self.hide = ""
        about = self.table.about
        about = f"<w:tblCaption w:val={quoteattr(about, _QUOTE)}/>" if about else ""
        made = (
            f'<w:tbl><w:tblPr><w:tblW w:w="{sum(widths)}" w:type="dxa"/>'
            f'{place}{line}<w:tblLayout w:type="fixed"/>'
            f"{'' if self.embedded else _marked(table)}{about}</w:tblPr>"
            f"<w:tblGrid>{grid}</w:tblGrid>{''.join(rows)}</w:tbl>"
        )
        return made if self.embedded else self.styled(made)

    def several(self, table: Table) -> str:
        """The parts of a page. Two tables without a paragraph between them are one."""
        out = [self.styled(self.titles())] if table.titles else []
        for strip in table.strips:
            if out:
                out.append(self.styled("<w:p/>" * strip.gap or _THIN))
            parts = []
            for one in strip.tables:
                self.use(one)
                parts.append(self.one())
            self.use(table)
            out.append(parts[0] if len(parts) == 1 else self.beside(strip, parts))
        return "".join(out)

    def titles(self) -> str:
        width = sum(self.widths)
        rows = "".join(self.title(x) for x in above(self.table) if isinstance(x, Line))
        return (
            f'<w:tbl><w:tblPr><w:tblW w:w="{width}" w:type="dxa"/>'
            '<w:jc w:val="center"/><w:tblLayout w:type="fixed"/></w:tblPr>'
            f'<w:tblGrid><w:gridCol w:w="{width}"/></w:tblGrid>{rows}</w:tbl>'
        )

    def beside(self, strip: Strip, parts: Sequence[str]) -> str:
        """A table with one row, and with a part in every second cell."""
        widths = [round(width * 1440) for width in strip.columns]
        start = strip.tables[0].page.margins[3] - self.table.page.margins[3]
        grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
        none = "".join(
            f'<w:{side} w:w="0" w:type="dxa"/>'
            for side in ("top", "left", "bottom", "right")
        )
        cells = [self.styled("<w:p/>")] * len(widths)
        thin = self.styled(_THIN)  # A cell ends with a paragraph.
        cells[::2] = [f"{part}{thin}" for part in parts]
        inner = "".join(
            f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/></w:tcPr>{cell}</w:tc>'
            for w, cell in zip(widths, cells, strict=True)
        )
        return (
            f'<w:tbl><w:tblPr><w:tblW w:w="{sum(widths)}" w:type="dxa"/>'
            f'<w:tblInd w:w="{round(start * 1440)}" w:type="dxa"/>'
            f'<w:tblLayout w:type="fixed"/><w:tblCellMar>{none}</w:tblCellMar>'
            f"</w:tblPr><w:tblGrid>{grid}</w:tblGrid><w:tr><w:trPr><w:cantSplit/>"
            f"</w:trPr>{inner}</w:tr></w:tbl>"
        )

    def section(self, page: Page) -> str:
        width, height = page.twips
        top, right, bottom, left = page.margin_twips
        turned = ' w:orient="landscape"' if page.orientation == "landscape" else ""
        targets = [entry[1] for entry in self.links]
        ends = "".join(
            f'<w:{kind}Reference r:id="rId{targets.index(f"{name}.xml") + 1}" '
            'w:type="default"/>'
            for kind in ("header", "footer")
            if (name := self.names.get(self.edge(self.table, kind)))
        )
        lines = max(1, len(self.table.page_header))
        head = max(360, top - round(page.font_size * 28) * lines)
        return (
            f"<w:sectPr>{ends}"
            f'<w:pgSz w:w="{width}" w:h="{height}"{turned}/>'
            f'<w:pgMar w:top="{top}" w:right="{right}" w:bottom="{bottom}" '
            f'w:left="{left}" w:header="{head}" w:footer="{bottom}" '
            f'w:gutter="0"/></w:sectPr>'
        )

    def header(self) -> str:
        bands = "".join(self.band(b, "bottom") for b in self.table.page_header)
        inner = self.styled(bands + self.low if bands else "<w:p/>")
        return f"{_XML}<w:hdr {NAMES}>{inner}</w:hdr>"

    def footer(self) -> str:
        out = []
        if notes := self.table.notes:
            out += ["<w:p/>"] * self.table.gaps.notes_above
            out.append(self.rule(notes[0].look.border_top))
            out += [self.paragraph("TabularFoot", note) for note in notes]
            if last := notes[-1].look.border_bottom:
                out += [self.rule(last), _THIN]
        if bands := self.table.page_footer:
            out += [*(self.band(band, "top") for band in bands), self.low]
        inner = self.styled("".join(out) or "<w:p/>")
        return f"{_XML}<w:ftr {NAMES}>{inner}</w:ftr>"

    def styled(self, xml: str) -> str:
        """The paragraphs of a table whose font is not that of the file.

        They get styles of their own, also because an empty one is as high as the font
        of its style.
        """
        if self.embedded:
            thin = '<w:spacing w:before="0" w:after="0" w:line="20"'
            return xml.replace("<w:p/>", self.empty).replace(
                '<w:spacing w:line="20"', thin
            )
        if not self.style:
            return xml

        def named(found: re.Match[str]) -> str:
            name = f'<w:pStyle w:val="{found[1] or "Tabular"}{self.style + 1}"/>'
            end = "</w:pPr></w:p>" if found[0] == "<w:p/>" else ""
            return f"<w:p><w:pPr>{name}{end}"

        return re.sub(r'<w:p/>|<w:p><w:pPr>(?:<w:pStyle w:val="(\w+)"/>)?', named, xml)

    def rule(self, border: Border | None) -> str:
        """A line beside the notes, as wide as the table and not as the page."""
        if border is None:
            return ""
        width = sum(self.widths)
        air = _THIN.replace('"20"', '"60"')  # 3 pt to the letters, as in a PDF.
        return (
            f'<w:tbl><w:tblPr><w:tblW w:w="{width}" w:type="dxa"/>'
            f'<w:jc w:val="{self.table.place}"/><w:tblLayout w:type="fixed"/>'
            "</w:tblPr>"
            f'<w:tblGrid><w:gridCol w:w="{width}"/></w:tblGrid><w:tr><w:tc><w:tcPr>'
            f'<w:tcW w:w="{width}" w:type="dxa"/><w:tcBorders><w:top w:space="0" '
            f"{_border(border)}/></w:tcBorders></w:tcPr>{air}</w:tc></w:tr></w:tbl>"
        )

    def band(self, band: Band, side: str) -> str:
        """A line at the edge of the paper: a table with a cell for each side."""
        page = self.table.page
        _, right, _, left = page.margin_twips
        width = page.twips[0] - left - right
        slots = band.slots
        each = width // len(slots)
        widths = [*[each] * (len(slots) - 1), width - each * (len(slots) - 1)]
        line = getattr(band.look, f"border_{side}")
        borders = "".join(
            f'<w:{s} w:space="0" {_border(line)}/>'
            if line and s == side
            else f'<w:{s} w:val="nil"/>'
            for s in ("top", "left", "bottom", "right")
        )
        props = _props(band.look)
        cells = "".join(
            f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/><w:tcBorders>{borders}'
            f"</w:tcBorders>{_shade(band.look)}</w:tcPr><w:p><w:pPr>"
            f'<w:jc w:val="{align}"/></w:pPr>{self.text(text, props)}</w:p></w:tc>'
            for w, (align, text) in zip(widths, slots, strict=True)
        )
        grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
        none = "".join(
            f'<w:{s} w:val="nil"/>'
            for s in ("top", "left", "bottom", "right", "insideH", "insideV")
        )
        return (
            f'<w:tbl><w:tblPr><w:tblW w:w="{width}" w:type="dxa"/>'
            f'<w:tblLayout w:type="fixed"/><w:tblBorders>{none}</w:tblBorders>'
            f"</w:tblPr><w:tblGrid>{grid}</w:tblGrid><w:tr>{cells}</w:tr></w:tbl>"
        )

    def link_part(self) -> str:
        return _links(self.links)

    # ---- rows ---------------------------------------------------------------

    def title(self, line: Line, head: bool = True) -> str:
        style = "TabularTitle" if head else "TabularFoot"
        paragraph = self.paragraph(style, line) if line.text else self.gap(head)
        borders = "".join(
            f'<w:{side} w:space="0" {_border(border)}/>'
            for side in ("top", "bottom")
            if (border := getattr(line.look, f"border_{side}"))
        )
        borders += "" if line.look.border_bottom else self.hide
        borders = f"<w:tcBorders>{borders}</w:tcBorders>" if borders else ""
        room = self.room(line) if head else self.room()
        # As far from the edges as in a PDF, so that the lines break at the same words.
        side = f'w:w="{round(self.table.page.pad_side * 20)}" w:type="dxa"'
        air = f"<w:tcMar><w:left {side}/><w:right {side}/></w:tcMar>"
        air = air if room != self.room() else ""
        return (
            f"<w:tr><w:trPr>{self.empty_beside(room)}"
            f"<w:{'tblHeader' if head else 'cantSplit'}/></w:trPr><w:tc><w:tcPr>"
            f'<w:tcW w:w="{room[1] - room[0]}" w:type="dxa"/>'
            f"{self.span(self.columns(room))}"
            f"{borders}{_shade(line.look)}{air}</w:tcPr>{paragraph}</w:tc></w:tr>"
        )

    def paragraph(self, style: str, line: Line) -> str:
        titles = style == "TabularTitle"
        titled = titles and not self.embedded
        base = Look(bold=True) if titled else Look()
        plain = "center" if titled else "left"
        align = line.look.align or plain
        jc = f'<w:jc w:val="{align}"/>' if align != plain or self.embedded else ""
        own = _props(line.look, base)
        shade = "" if titles else _shade(line.look)
        named = "" if self.embedded else f'<w:pStyle w:val="{style}"/>'
        # In a text, a title is not alone at the end of a page.
        keep = "<w:keepNext/>" if titles and self.embedded else ""
        aside = 0 if titles or self.embedded else self.table.notes_start
        return (
            f"<w:p><w:pPr>{named}{keep}{shade}{self.tight}"
            f"{self.indent(aside)}{jc}"
            f"{_run(self.own | own) if self.embedded else ''}</w:pPr>"
            f"{self.text(line.text, own)}</w:p>"
        )

    def after(self, low: int) -> str:
        if self.tight:
            return self.tight.replace('w:after="0"', f'w:after="{low}"')
        return f'<w:spacing w:after="{low}"/>' if low else ""

    def room(self, line: Line | Row | None = None) -> tuple[int, int]:
        """Where a row begins and ends: the table, or a title that is wider."""
        start, end = self.table.start, self.table.start + self.table.edges[-1]
        wider = beyond(self.table, line) if line and self.grid else None
        return wider or (start, end)

    def columns(self, room: tuple[int, int]) -> int:
        """How many columns of the grid a cell has that is as wide as its row."""
        if not self.grid:
            return len(self.widths)
        return self.grid.index(room[1]) - self.grid.index(room[0])

    def empty_beside(self, room: tuple[int, int]) -> str:
        """The part of the grid that stands empty before and after a row."""
        if not self.grid:
            return ""
        counts, widths = "", ""
        for side, start, end in (
            ("Before", self.grid[0], room[0]),
            ("After", room[1], self.grid[-1]),
        ):
            if start < end:
                count = self.columns((start, end))
                counts += f'<w:grid{side} w:val="{count}"/>'
                widths += f'<w:w{side} w:w="{end - start}" w:type="dxa"/>'
        return counts + widths

    def span(self, count: int, rows: int = 1) -> str:
        over = f'<w:gridSpan w:val="{count}"/>' if count > 1 else ""
        if rows == 1:
            return over
        return over + ('<w:vMerge w:val="restart"/>' if rows else "<w:vMerge/>")

    def row(self, row: Row, header: bool) -> str:
        kind = "tblHeader" if header else "cantSplit"
        out = []
        at = 0
        room = self.room(row if row.kind == "section" else None)
        for cell in row.cells:
            width = sum(self.widths[at : at + cell.columns])
            at += cell.columns
            if row.kind == "section":  # one cell, as wide as its text may be
                cell = replace(cell, columns=self.columns(room))
                width = room[1] - room[0]
            out.append(self.cell(cell, width, header, row))
        height = least(row)
        rule = "exact" if row.kind == "figure" else "atLeast"
        high = f'<w:trHeight w:val="{height}" w:hRule="{rule}"/>' if height else ""
        whole = "" if row.divided else f"<w:{kind}/>"
        says = f"{self.empty_beside(room)}{whole}{high}"
        return f"<w:tr><w:trPr>{says}</w:trPr>{''.join(out)}</w:tr>"

    def cell(self, cell: Cell, width: int, header: bool, row: Row) -> str:
        line, gap, cell = under(row, cell)
        look = turned(cell.look)
        empty = row.kind == "spanner" and not (cell.text or line or row.height)
        space = 'w:space="0" ' if header else ""
        borders = "".join(
            f"<w:{side} {space}{_border(border)}/>"
            for side in ("top", "left", "bottom", "right")
            if (border := getattr(look, f"border_{side}")) is not None
        )
        if self.hide and look.border_bottom is None:
            right = borders.find("<w:right")
            at = right if right >= 0 else len(borders)
            borders = borders[:at] + self.hide + borders[at:]
        borders = f"<w:tcBorders>{borders}</w:tcBorders>" if borders else ""
        side = self.table.page.pad_side
        low = 0 if empty else tail(look)
        pads = {
            "top": look.pad_top,
            "left": side if look.pad_left is None else look.pad_left,
            "bottom": look.pad_bottom,
            "right": side if look.pad_right is None else look.pad_right,
        }
        sizes = {name: round(pad * 20) for name, pad in pads.items() if pad is not None}
        if low:
            sizes["bottom"] -= low
        margins = "".join(
            f'<w:{name} w:w="{size}" w:type="dxa"/>' for name, size in sizes.items()
        )
        valign = (
            f'<w:vAlign w:val="{_VALIGN[look.valign]}"/>'
            if look.valign and look.valign != "top"
            else ""
        )
        indent = round(cell.indent * self.table.indent * 20)
        left = self.indent(indent)
        to = look.align or ("left" if self.embedded else "")
        align = f'<w:jc w:val="{to}"/>' if to else ""
        text = cell.text
        if not text and (not header or row.kind == "blank"):
            text = (Piece("" if look.align else " "),)
        # The end of the paragraph is as high as its font, also without text.
        own = self.embedded or (row.height is not None and look.size)
        end = _run(self.own | _props(look)) if own else ""
        rule = f'<w:bottom w:space="{gap // 20}" {_border(line)}/>' if line else ""
        rule = f"<w:pBdr>{rule}</w:pBdr>" if rule else ""
        keep = row.keep or (header and self.embedded)
        turn = f'<w:textDirection w:val="{_TURN[look.rotate]}"/>' if look.rotate else ""
        paragraph = (
            f"<w:p><w:pPr>{'<w:keepNext/>' if keep else ''}"
            f"{rule}{self.after(low)}{left}{align}{end}</w:pPr>"
            f"{self.text(text, _props(look))}</w:p>"
        )
        return (
            f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>'
            f"{self.span(cell.columns, cell.rows)}"
            f"{borders}{_shade(look)}"
            f"<w:tcMar>{margins}</w:tcMar>{turn}{valign}</w:tcPr>"
            f"{self.gap(header) if empty else paragraph}</w:tc>"
        )

    # ---- text ---------------------------------------------------------------

    def text(self, text: Text, props: dict[str, str]) -> str:
        mark, self.mark = self.mark, ""
        return mark + "".join(self.piece(piece, props) for piece in text)

    def piece(self, piece: Piece, props: dict[str, str]) -> str:
        props = self.own | props
        if piece.image:
            return self.picture(piece.image)
        if piece.look is not None:
            off = [k for n, k in _NOT.items() if getattr(piece.look, n) is False]
            props = {k: v for k, v in props.items() if k not in off}
            props |= _props(piece.look)
            if piece.look.background:
                props["shd"] = _shade(piece.look)
        if piece.link:
            props = {"rStyle": '<w:rStyle w:val="Hyperlink"/>'} | props
        more = f'<w:vertAlign w:val="{piece.script}script"/>' if piece.script else ""
        inner = _run(props, more)
        if piece.field:
            # Word puts the number in when it opens the file.
            number = self.numbers.get(id(self.table), 0)
            alone = self.sizes.get(number, 1) == 1
            code = field_code(piece.field, f"table_{number}", alone)
            if "{" in code:
                return _calculated(code, inner)
            word = f"{code} \\* MERGEFORMAT"
            run = f"<w:r>{inner}<w:t>1</w:t></w:r>"
            return f'<w:fldSimple w:instr="{word}">{run}</w:fldSimple>'
        runs = "<w:r><w:br/></w:r>".join(
            f'<w:r>{inner}<w:t xml:space="preserve">{escape(line)}</w:t></w:r>'
            for line in piece.text.split("\n")
        )
        if not piece.link:
            return runs
        if piece.link.startswith("#"):
            anchor = escape(piece.link[1:], {'"': "&quot;"})
            return f'<w:hyperlink w:anchor="{anchor}">{runs}</w:hyperlink>'
        if self.embedded:
            code = quoteattr(f' HYPERLINK "{piece.link.replace(chr(34), "%22")}" ')
            return f"<w:fldSimple w:instr={code}>{runs}</w:fldSimple>"
        number = self.linked("hyperlink", piece.link, ' TargetMode="External"')
        return f'<w:hyperlink r:id="rId{number}">{runs}</w:hyperlink>'

    def linked(self, kind: str, target: str, mode: str = "") -> int:
        """The number under which this part knows a link or picture."""
        entry = (kind, target, mode)
        if entry not in self.current:
            self.current.append(entry)
        return self.current.index(entry) + 1

    def picture(self, image: Image) -> str:
        if self.attach is not None:
            link = self.attach(image.data)
        elif self.embedded:
            # A picture needs a file of its own, which Quarto does not take.
            return f"<w:r><w:t>{escape(image.alt)}</w:t></w:r>"
        else:
            new = f"word/media/image{len(self.media) + 1}.{image.kind}"
            name = self.media.setdefault(image.data, new)
            link = f"rId{self.linked('image', name.removeprefix('word/'))}"
        self.pictures += 1
        size = f'cx="{round(image.width * _EMU)}" cy="{round(image.height * _EMU)}"'
        named = f'id="{self.pictures}" name="Picture {self.pictures}"'
        alt = f" descr={quoteattr(image.alt)}" if image.alt else ""
        kind = "http://schemas.openxmlformats.org/drawingml/2006/picture"
        return (
            '<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
            f"<wp:extent {size}/><wp:docPr {named}{alt}/>"
            f'<a:graphic><a:graphicData uri="{kind}"><pic:pic><pic:nvPicPr>'
            f"<pic:cNvPr {named}/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill>"
            f'<a:blip r:embed="{link}"/><a:stretch><a:fillRect/></a:stretch>'
            f'</pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext {size}/>'
            '</a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
            "</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>"
        )


def _calculated(code: str, look: str) -> str:
    """A field with fields inside it, which ``field_code`` has in brackets."""
    begin, half, end = (
        f'<w:r>{look}<w:fldChar w:fldCharType="{kind}"/></w:r>'
        for kind in ("begin", "separate", "end")
    )

    def said(words: str) -> str:
        words = f'<w:instrText xml:space="preserve">{words}</w:instrText>'
        return f"<w:r>{look}{words}</w:r>"

    out = begin
    for i, words in enumerate(re.split("[{}]", code)):
        out += f"{begin}{said(words)}{end}" if i % 2 else said(words)
    return f"{out}{half}<w:r>{look}<w:t>1</w:t></w:r>{end}"


def _bookmark(name: str, number: int) -> str:
    return (
        f'<w:bookmarkStart w:id="{number}" w:name="{name}"/>'
        f'<w:bookmarkEnd w:id="{number}"/>'
    )


def _marked(table: Table) -> str:
    """For a screen reader: the first rows are the header, the first column names rows.

    Nothing looks different, because no style of a table stands behind it. In the file
    of another program one can, so there it is not said.
    """
    row, column = bool(table.header), bool(table.labels)
    value = 0x0600 + 0x0020 * row + 0x0080 * column  # the same, for an old Word
    return (
        f'<w:tblLook w:val="{value:04X}" w:firstRow="{row:d}" w:lastRow="0" '
        f'w:firstColumn="{column:d}" w:lastColumn="0" w:noHBand="1" w:noVBand="1"/>'
    )


def _entry(kind: str, words: str) -> str:
    r"""A field without a text, which a list of tables finds: ``TC "Table 1" \\f T``."""
    words = escape(re.sub(r'(["\\])', r"\\\1", words))
    parts = (
        '<w:fldChar w:fldCharType="begin"/>',
        f'<w:instrText xml:space="preserve"> TC "{words}" \\f {kind} \\l 1 '
        "</w:instrText>",
        '<w:fldChar w:fldCharType="end"/>',
    )
    return "".join(f"<w:r>{part}</w:r>" for part in parts)


def _edge(table: Table, kind: str) -> tuple[object, ...]:
    """All that the header or footer of the paper needs. Tables with the same share it.

    At 2 and 3 is what it prints.
    """
    if kind == "header":
        return kind, table.page, table.page_header, ()
    notes = table.notes
    lines = notes and (notes[0].look.border_top or notes[-1].look.border_bottom)
    width = (table.place, table.edges[-1:]) if lines else ()
    look = (table.gaps.notes_above, width, table.notes_start) if notes else ()
    return kind, table.page, table.page_footer, notes, look


def _run(props: dict[str, str], more: str = "") -> str:
    inner = "".join(props[name] for name in _ORDER if name in props) + more
    return f"<w:rPr>{inner}</w:rPr>" if inner else ""


def _props(look: Look, base: Look | None = None) -> dict[str, str]:
    """What a look says about text, by the name of its element."""
    out = {}
    if look.font:
        out["rFonts"] = _face(look.font)
    for name, on in (("b", look.bold), ("i", look.italic), ("strike", look.strike)):
        if on and not (name == "b" and base is not None and base.bold):
            out[name] = f"<w:{name}/>"
    if base is not None and base.bold and look.bold is False:
        # The style of the paragraph is bold, so silence would mean bold.
        out["b"] = '<w:b w:val="0"/>'
    if look.color:
        out["color"] = f'<w:color w:val="{look.color[1:]}"/>'
    if look.size:
        half = round(look.size * 2)
        out["sz"] = f'<w:sz w:val="{half}"/>'
        out["szCs"] = f'<w:szCs w:val="{half}"/>'
    if look.underline:
        out["u"] = '<w:u w:val="single"/>'
    return out


def _shade(look: Look) -> str:
    if not look.background:
        return ""
    return f'<w:shd w:val="clear" w:color="auto" w:fill="{look.background[1:]}"/>'


def _face(font: str) -> str:
    name = escape(font, {'"': "&quot;"})
    return f'<w:rFonts w:ascii="{name}" w:hAnsi="{name}" w:cs="{name}"/>'


def _border(border: Border) -> str:
    size = max(2, round(border.width * 8))
    return f'w:val="{_BORDER[border.style]}" w:sz="{size}" w:color="{border.color[1:]}"'


# ---- the small parts --------------------------------------------------------


def _links(entries: list[tuple[str, str, str]]) -> str:
    links = "".join(
        f'<Relationship Id="rId{i}" Type="{_OFFICE}/relationships/{kind}" '
        f"Target={quoteattr(target)}{mode}/>"
        for i, (kind, target, mode) in enumerate(entries, 1)
    )
    return (
        f'{_XML}<Relationships xmlns="{_PACKAGE}/relationships">{links}</Relationships>'
    )


def _root_links() -> str:
    links = (
        (f"{_OFFICE}/relationships/officeDocument", "word/document.xml"),
        (f"{_PACKAGE}/relationships/metadata/core-properties", "docProps/core.xml"),
        (f"{_OFFICE}/relationships/extended-properties", "docProps/app.xml"),
    )
    inner = "".join(
        f'<Relationship Id="rId{i}" Type="{kind}" Target="{target}"/>'
        for i, (kind, target) in enumerate(links, 1)
    )
    return (
        f'{_XML}<Relationships xmlns="{_PACKAGE}/relationships">{inner}</Relationships>'
    )


def _content_types(edges: Sequence[str], kinds: Sequence[str]) -> str:
    office = "application/vnd.openxmlformats-officedocument"
    word = f"{office}.wordprocessingml"
    parts = {
        "docProps/app.xml": f"{office}.extended-properties+xml",
        "docProps/core.xml": (
            "application/vnd.openxmlformats-package.core-properties+xml"
        ),
        "word/document.xml": f"{word}.document.main+xml",
        "word/fontTable.xml": f"{word}.fontTable+xml",
        "word/settings.xml": f"{word}.settings+xml",
        "word/styles.xml": f"{word}.styles+xml",
        "word/theme/theme1.xml": f"{office}.theme+xml",
        "word/webSettings.xml": f"{word}.webSettings+xml",
    }
    parts |= {f"word/{name}.xml": f"{word}.{name[:6]}+xml" for name in edges}
    pictures = "".join(
        f'<Default Extension="{kind}" ContentType="image/{kind}"/>' for kind in kinds
    )
    inner = "".join(
        f'<Override PartName="/{name}" ContentType="{kind}"/>'
        for name, kind in parts.items()
    )
    return (
        f'{_XML}<Types xmlns="{_PACKAGE}/content-types"><Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        f'<Default Extension="xml" ContentType="application/xml"/>'
        f"{pictures}{inner}</Types>"
    )


def _app() -> str:
    return (
        f'{_XML}<Properties xmlns="{_OFFICE}/extended-properties" '
        f'xmlns:vt="{_OFFICE}/docPropsVTypes"><Application>tabreport (Python)'
        "</Application><AppVersion>16.0000</AppVersion></Properties>"
    )


def _core(table: Table) -> str:
    title = table.name
    dates = "".join(
        f'<dcterms:{name} xsi:type="dcterms:W3CDTF">1980-01-01T00:00:00Z'
        f"</dcterms:{name}>"
        for name in ("created", "modified")
    )
    return (
        f'{_XML}<cp:coreProperties xmlns:cp="{_PACKAGE}/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f"<dc:title>{escape(title)}</dc:title><dc:creator>tabreport</dc:creator>"
        f"{dates}</cp:coreProperties>"
    )


def _font_table(pages: Sequence[tuple[str, float]]) -> str:
    fonts = dict.fromkeys(_font(font) for font, _ in pages)
    return f"{_XML}<w:fonts {NAMES}>{''.join(fonts)}</w:fonts>"


def _font(name: str) -> str:
    known = generic(name)
    if known is None:
        return f"<w:font w:name={quoteattr(name)}/>"
    kind = known[1]
    names = FAMILIES[kind]
    panose, group, pitch, first, second = _FACES[kind]
    out = []
    for name, after in zip(names, (*names[1:], None), strict=True):
        other = f'<w:altName w:val="{after}"/>' if after else ""
        out.append(
            f'<w:font w:name="{name}">{other}<w:panose1 w:val="{panose}"/>'
            f'<w:charset w:val="00"/><w:family w:val="{group}"/>'
            f'<w:pitch w:val="{pitch}"/><w:sig w:usb0="{first}" w:usb1="{second}" '
            'w:usb2="00000009" w:usb3="00000000" w:csb0="000001FF" '
            'w:csb1="00000000"/></w:font>'
        )
    return "".join(out)


def _settings() -> str:
    return (
        f'{_XML}<w:settings {NAMES}><w:defaultTabStop w:val="720"/><w:compat>'
        '<w:compatSetting w:name="compatibilityMode" '
        'w:uri="http://schemas.microsoft.com/office/word" w:val="15"/>'
        "</w:compat></w:settings>"
    )


def _styles(pages: Sequence[tuple[str, float]]) -> str:
    font, size = pages[0]
    half = round(size * 2)
    more = ""
    for i, (other, points) in enumerate(pages[1:], 2):
        own = round(points * 2)
        more += (
            f'<w:style w:type="paragraph" w:customStyle="1" w:styleId="Tabular{i}">'
            f'<w:name w:val="Tabular {i}"/><w:basedOn w:val="Normal"/><w:qFormat/>'
            f'<w:rPr>{_face(other)}<w:sz w:val="{own}"/><w:szCs w:val="{own}"/>'
            "</w:rPr></w:style>"
        )
        for key, name, look in (
            (
                "Title",
                "Title",
                '<w:pPr><w:jc w:val="center"/></w:pPr><w:rPr><w:b/></w:rPr>',
            ),
            ("Foot", "Footnote", '<w:pPr><w:jc w:val="left"/></w:pPr>'),
        ):
            more += (
                '<w:style w:type="paragraph" w:customStyle="1" '
                f'w:styleId="Tabular{key}{i}"><w:name w:val="Tabular {name} {i}"/>'
                f'<w:basedOn w:val="Tabular{i}"/><w:qFormat/>{look}</w:style>'
            )
    return (
        f"{_XML}<w:styles {NAMES}><w:docDefaults><w:rPrDefault><w:rPr>"
        f'{_face(font)}<w:sz w:val="{half}"/><w:szCs w:val="{half}"/>'
        '<w:lang w:val="en-US" w:eastAsia="en-US" w:bidi="ar-SA"/>'
        "</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>"
        '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/>'
        "</w:pPr></w:pPrDefault></w:docDefaults>"
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
        '<w:name w:val="Normal"/><w:qFormat/></w:style>'
        '<w:style w:type="character" w:default="1" '
        'w:styleId="DefaultParagraphFont"><w:name w:val="Default Paragraph Font"/>'
        '<w:uiPriority w:val="1"/><w:semiHidden/><w:unhideWhenUsed/></w:style>'
        '<w:style w:type="paragraph" w:customStyle="1" w:styleId="TabularTitle">'
        '<w:name w:val="Tabular Title"/><w:basedOn w:val="Normal"/><w:qFormat/>'
        '<w:pPr><w:jc w:val="center"/></w:pPr><w:rPr><w:b/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:customStyle="1" w:styleId="TabularFoot">'
        '<w:name w:val="Tabular Footnote"/><w:basedOn w:val="Normal"/><w:qFormat/>'
        '<w:pPr><w:jc w:val="left"/></w:pPr></w:style>'
        '<w:style w:type="character" w:styleId="Hyperlink">'
        '<w:name w:val="Hyperlink"/><w:basedOn w:val="DefaultParagraphFont"/>'
        '<w:uiPriority w:val="99"/><w:unhideWhenUsed/><w:rPr>'
        '<w:color w:val="0563C1"/><w:u w:val="single"/></w:rPr></w:style>'
        f"{more}</w:styles>"
    )
