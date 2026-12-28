"""Write the finished table as a Word file. Word breaks the pages."""

from __future__ import annotations

import io
import zipfile
from collections.abc import Sequence
from importlib.resources import files
from itertools import pairwise
from xml.sax.saxutils import escape, quoteattr

from .._measure import FAMILIES, family
from .._model import Border, Cell, Line, Look, Page, Piece, Row, Table, Text
from . import above

_XML = '<?xml version="1.0" encoding="UTF-8"?>\n'
_OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
_NAMES = " ".join(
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
# The order Word asks for inside <w:rPr>.
_ORDER = ("rStyle", "rFonts", "b", "i", "strike", "color", "sz", "szCs", "u")


def render(tables: Sequence[Table]) -> bytes:
    writer = _Writer(tables)
    table = tables[0]
    parts = {
        "[Content_Types].xml": _content_types(bool(table.notes)),
        "_rels/.rels": _root_links(),
        "docProps/app.xml": _app(),
        "docProps/core.xml": _core(table),
        "word/document.xml": writer.document(),
        "word/_rels/document.xml.rels": writer.link_part(),
        "word/fontTable.xml": _font_table(table.page),
        "word/settings.xml": _settings(),
        "word/styles.xml": _styles(table.page),
        "word/theme/theme1.xml": files("tabular_report")
        .joinpath("_data/theme1.xml")
        .read_text("utf-8"),
        "word/webSettings.xml": (
            f"{_XML}<w:webSettings {_NAMES}><w:allowPNG/>"
            "<w:doNotSaveAsSingleFile/></w:webSettings>"
        ),
    }
    if table.notes:
        parts["word/footer1.xml"] = writer.footer()
        if writer.footer_links:
            parts["word/_rels/footer1.xml.rels"] = _links(writer.footer_links)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in parts.items():
            # A fixed date, so that the same table gives the same file.
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, content.encode("utf-8"))
    return out.getvalue()


class _Writer:
    def __init__(self, tables: Sequence[Table]) -> None:
        self.tables = tables
        self.use(tables[0])
        self.links: list[tuple[str, str, str]] = [
            ("styles", "styles.xml", ""),
            ("settings", "settings.xml", ""),
            ("theme", "theme/theme1.xml", ""),
            ("fontTable", "fontTable.xml", ""),
            ("webSettings", "webSettings.xml", ""),
        ]
        if self.table.notes:
            self.links.append(("footer", "footer1.xml", ""))
        self.footer_links: list[tuple[str, str, str]] = []
        self.current = self.links

    def use(self, table: Table) -> None:
        self.table = table
        self.widths = [b - a for a, b in pairwise((0, *table.edges))]

    # ---- parts --------------------------------------------------------------

    def document(self) -> str:
        parts: list[str] = []
        for table in self.tables:
            self.use(table)
            # The end of a section stands in the paragraph after its table.
            if parts:
                section = self.section(table.page)
                parts.append(f"<w:p><w:pPr>{section}</w:pPr></w:p>")
            parts.append(self.one())
        parts.append(self.section(self.table.page))
        return (
            f"{_XML}<w:document {_NAMES}><w:body>{''.join(parts)}</w:body></w:document>"
        )

    def one(self) -> str:
        table = self.table
        grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in self.widths)
        rows = [
            self.row(line, header=True) if isinstance(line, Row) else self.title(line)
            for line in above(table, continued=True)
        ]
        header = (row for row in table.header if row.kind != "section")
        rows += [self.row(row, header=True) for row in header]
        rows += [self.row(row, header=False) for row in table.body]
        return (
            f'<w:tbl><w:tblPr><w:tblW w:w="{sum(self.widths)}" w:type="dxa"/>'
            '<w:jc w:val="center"/><w:tblLayout w:type="fixed"/></w:tblPr>'
            f"<w:tblGrid>{grid}</w:tblGrid>{''.join(rows)}</w:tbl>"
        )

    def section(self, page: Page) -> str:
        width, height = page.twips
        top, right, bottom, left = page.margin_twips
        turned = ' w:orient="landscape"' if page.orientation == "landscape" else ""
        foot = '<w:footerReference r:id="rId6" w:type="default"/>'
        head = max(360, top - round(page.font_size * 28))
        return (
            f"<w:sectPr>{foot if self.table.notes else ''}"
            f'<w:pgSz w:w="{width}" w:h="{height}"{turned}/>'
            f'<w:pgMar w:top="{top}" w:right="{right}" w:bottom="{bottom}" '
            f'w:left="{left}" w:header="{head}" w:footer="{bottom}" '
            f'w:gutter="0"/></w:sectPr>'
        )

    def footer(self) -> str:
        self.current = self.footer_links
        notes = "".join(self.paragraph("TabularFoot", n) for n in self.table.notes)
        self.current = self.links
        return f"{_XML}<w:ftr {_NAMES}>{notes}</w:ftr>"

    def link_part(self) -> str:
        return _links(self.links)

    # ---- rows ---------------------------------------------------------------

    def title(self, line: Line) -> str:
        paragraph = self.paragraph("TabularTitle", line) if line.text else "<w:p/>"
        return (
            "<w:tr><w:trPr><w:tblHeader/></w:trPr><w:tc><w:tcPr>"
            f'<w:tcW w:w="{sum(self.widths)}" w:type="dxa"/>{self.span(None)}'
            f"</w:tcPr>{paragraph}</w:tc></w:tr>"
        )

    def paragraph(self, style: str, line: Line) -> str:
        base = Look(bold=True) if style == "TabularTitle" else Look()
        plain = "center" if style == "TabularTitle" else "left"
        align = line.look.align or plain
        jc = f'<w:jc w:val="{align}"/>' if align != plain else ""
        own = _props(line.look, base)
        return (
            f'<w:p><w:pPr><w:pStyle w:val="{style}"/>{jc}</w:pPr>'
            f"{self.text(line.text, own)}</w:p>"
        )

    def span(self, count: int | None, rows: int = 1) -> str:
        count = len(self.widths) if count is None else count
        over = f'<w:gridSpan w:val="{count}"/>' if count > 1 else ""
        if rows == 1:
            return over
        return over + ('<w:vMerge w:val="restart"/>' if rows else "<w:vMerge/>")

    def row(self, row: Row, header: bool) -> str:
        kind = "tblHeader" if header else "cantSplit"
        out = []
        at = 0
        for cell in row.cells:
            width = sum(self.widths[at : at + cell.columns])
            at += cell.columns
            empty = row.kind == "spanner" and not cell.text
            out.append(self.cell(cell, width, header, row.keep, empty))
        return f"<w:tr><w:trPr><w:{kind}/></w:trPr>{''.join(out)}</w:tr>"

    def cell(
        self, cell: Cell, width: int, header: bool, keep: bool, empty: bool
    ) -> str:
        look = cell.look
        space = 'w:space="0" ' if header else ""
        borders = "".join(
            f"<w:{side} {space}{_border(border)}/>"
            for side in ("top", "left", "bottom", "right")
            if (border := getattr(look, f"border_{side}")) is not None
        )
        borders = f"<w:tcBorders>{borders}</w:tcBorders>" if borders else ""
        shade = (
            f'<w:shd w:val="clear" w:color="auto" w:fill="{look.background[1:]}"/>'
            if look.background
            else ""
        )
        side = self.table.page.pad_side
        pads = {
            "top": look.pad_top,
            "left": side if look.pad_left is None else look.pad_left,
            "bottom": look.pad_bottom,
            "right": side if look.pad_right is None else look.pad_right,
        }
        margins = "".join(
            f'<w:{name} w:w="{round(pad * 20)}" w:type="dxa"/>'
            for name, pad in pads.items()
            if pad is not None
        )
        valign = (
            f'<w:vAlign w:val="{_VALIGN[look.valign]}"/>'
            if look.valign and look.valign != "top"
            else ""
        )
        indent = round(cell.indent * self.table.indent * 20)
        left = f'<w:ind w:left="{indent}"/>' if indent else ""
        align = f'<w:jc w:val="{look.align}"/>' if look.align else ""
        text = cell.text or (Piece("" if look.align else " "),)
        paragraph = (
            f"<w:p><w:pPr>{'<w:keepNext/>' if keep else ''}{left}{align}</w:pPr>"
            f"{self.text(text, _props(look))}</w:p>"
        )
        return (
            f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>'
            f"{self.span(cell.columns, cell.rows)}"
            f"{borders}{shade}"
            f"<w:tcMar>{margins}</w:tcMar>{valign}</w:tcPr>"
            f"{'<w:p/>' if empty else paragraph}</w:tc>"
        )

    # ---- text ---------------------------------------------------------------

    def text(self, text: Text, props: dict[str, str]) -> str:
        return "".join(self.piece(piece, props) for piece in text)

    def piece(self, piece: Piece, props: dict[str, str]) -> str:
        if piece.look is not None:
            props = props | _props(piece.look)
        if piece.link:
            props = {"rStyle": '<w:rStyle w:val="Hyperlink"/>'} | props
        inner = "".join(props[name] for name in _ORDER if name in props)
        if piece.script:
            inner += f'<w:vertAlign w:val="{piece.script}script"/>'
        inner = f"<w:rPr>{inner}</w:rPr>" if inner else ""
        runs = "<w:r><w:br/></w:r>".join(
            f'<w:r>{inner}<w:t xml:space="preserve">{escape(line)}</w:t></w:r>'
            for line in piece.text.split("\n")
        )
        if not piece.link:
            return runs
        if piece.link.startswith("#"):
            anchor = escape(piece.link[1:], {'"': "&quot;"})
            return f'<w:hyperlink w:anchor="{anchor}">{runs}</w:hyperlink>'
        entry = ("hyperlink", piece.link, ' TargetMode="External"')
        if entry not in self.current:
            self.current.append(entry)
        number = self.current.index(entry) + 1
        return f'<w:hyperlink r:id="rId{number}">{runs}</w:hyperlink>'


def _props(look: Look, base: Look | None = None) -> dict[str, str]:
    """What a look says about text, by the name of its element."""
    out = {}
    if look.font:
        out["rFonts"] = _face(look.font)
    for name, on in (("b", look.bold), ("i", look.italic), ("strike", look.strike)):
        if on and not (name == "b" and base is not None and base.bold):
            out[name] = f"<w:{name}/>"
    if look.color:
        out["color"] = f'<w:color w:val="{look.color[1:]}"/>'
    if look.size:
        half = round(look.size * 2)
        out["sz"] = f'<w:sz w:val="{half}"/>'
        out["szCs"] = f'<w:szCs w:val="{half}"/>'
    if look.underline:
        out["u"] = '<w:u w:val="single"/>'
    return out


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


def _content_types(notes: bool) -> str:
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
    if notes:
        parts["word/footer1.xml"] = f"{word}.footer+xml"
    inner = "".join(
        f'<Override PartName="/{name}" ContentType="{kind}"/>'
        for name, kind in parts.items()
    )
    return (
        f'{_XML}<Types xmlns="{_PACKAGE}/content-types"><Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        f'<Default Extension="xml" ContentType="application/xml"/>{inner}</Types>'
    )


def _app() -> str:
    return (
        f'{_XML}<Properties xmlns="{_OFFICE}/extended-properties" '
        f'xmlns:vt="{_OFFICE}/docPropsVTypes"><Application>tabular-report (Python)'
        "</Application><AppVersion>16.0000</AppVersion></Properties>"
    )


def _core(table: Table) -> str:
    title = "".join(p.text for p in table.titles[0].text) if table.titles else ""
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
        f"<dc:title>{escape(title)}</dc:title><dc:creator>tabular-report</dc:creator>"
        f"{dates}</cp:coreProperties>"
    )


def _font_table(page: Page) -> str:
    kind = family(page.font)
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
    return f"{_XML}<w:fonts {_NAMES}>{''.join(out)}</w:fonts>"


def _settings() -> str:
    return (
        f'{_XML}<w:settings {_NAMES}><w:defaultTabStop w:val="720"/><w:compat>'
        '<w:compatSetting w:name="compatibilityMode" '
        'w:uri="http://schemas.microsoft.com/office/word" w:val="15"/>'
        "</w:compat></w:settings>"
    )


def _styles(page: Page) -> str:
    half = round(page.font_size * 2)
    return (
        f"{_XML}<w:styles {_NAMES}><w:docDefaults><w:rPrDefault><w:rPr>"
        f'{_face(page.font)}<w:sz w:val="{half}"/><w:szCs w:val="{half}"/>'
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
        '<w:color w:val="0563C1"/><w:u w:val="single"/></w:rPr></w:style></w:styles>'
    )
