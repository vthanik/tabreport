"""Read the written files back without any code of the package."""

import io
import re
import zipfile
from html.parser import HTMLParser

import docx
import pdfplumber


def unmarked(text: str) -> str:
    """Word and RTF without the hidden marks for a list of tables."""
    text = re.sub(r"\{\\tc\\tcf\d+\\tcl1\{\\v [^}]*\}\}", "", text)
    field = r'<w:r><w:fldChar w:fldCharType="{}"/></w:r>'
    words = r"<w:r><w:instrText [^>]*> TC [^<]*</w:instrText></w:r>"
    return re.sub(field.format("begin") + words + field.format("end"), "", text)


def rtf_rows(raw: bytes) -> list[list[str]]:
    """The text of every table row of an RTF file."""
    text = unmarked(raw.decode("ascii"))
    out = []
    for row in re.findall(r"\\trowd(.*?)\\row\n", text, re.DOTALL):
        cells = re.findall(r"\\pard\\plain\\intbl(.*?)\\cell\n", row, re.DOTALL)
        out.append([_rtf_text(cell) for cell in cells])
    return out


def _rtf_text(cell: str) -> str:
    units = b""
    out = []
    token = r"\\([\\{}~])|\\u(-?\d+)\?|\\([a-z]+)(?:-?\d+)? ?|([{}])|(.)"
    for sign, unit, word, _, char in re.findall(token, cell, re.DOTALL):
        if unit:
            units += (int(unit) % 65536).to_bytes(2, "little")
            continue
        out.append(units.decode("utf-16-le"))
        units = b""
        out.append("\u00a0" if sign == "~" else sign or char)
        if word == "line":
            out.append("\n")
    return "".join(out) + units.decode("utf-16-le")


def docx_rows(raw: bytes) -> list[list[str]]:
    """The text of every table row of a Word file, read by python-docx."""
    tables = docx.Document(io.BytesIO(raw)).tables
    return [[c.text for c in row.cells] for table in tables for row in table.rows]


def docx_parts(raw: bytes) -> dict[str, str]:
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        assert archive.testzip() is None
        names = [n for n in archive.namelist() if not n.startswith("word/media/")]
        return {n: archive.read(n).decode("utf-8") for n in names}


def pdf_words(raw: bytes) -> list[list[dict]]:
    """The words of every page of a PDF with their places."""
    with pdfplumber.open(io.BytesIO(raw)) as file:
        return [
            page.extract_words(keep_blank_chars=False, use_text_flow=False)
            for page in file.pages
        ]


def pdf_lines(raw: bytes) -> list[list[str]]:
    """The lines of text of every page of a PDF, spaces joined."""
    out = []
    for words in pdf_words(raw):
        lines: dict[float, list[dict]] = {}
        for word in words:
            at = next((y for y in lines if abs(y - word["bottom"]) < 2), None)
            lines.setdefault(word["bottom"] if at is None else at, []).append(word)
        out.append(
            [
                " ".join(w["text"] for w in sorted(ws, key=lambda w: w["x0"]))
                for _, ws in sorted(lines.items())
            ]
        )
    return out


def plain(text: str) -> str:
    """Without the spaces that line numbers up."""
    return re.sub(r"[\s\u00a0]+", "", text)


class _Html(HTMLParser):
    """Rows of cells, a merged cell once for each place that it covers."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[dict[int, str]] = []
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.cell: list[str] | None = None
        self.down: dict[tuple[int, int], str] = {}

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag == "tr":
            self.rows.append({})
        elif tag in ("td", "th"):
            self.span = dict(attrs)
            self.cell = []
        elif tag == "br" and self.cell is not None:
            self.cell.append("\n")

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag not in ("tr", "td", "th"):
            return
        at, row = len(self.rows) - 1, self.rows[-1]
        if tag == "tr":
            row |= {j: text for (i, j), text in self.down.items() if i == at}
            return
        text = "".join(self.cell)
        column = 0
        while column in row or (at, column) in self.down:
            row.setdefault(column, self.down.get((at, column), ""))
            column += 1
        for i in range(int(self.span.get("colspan", 1))):
            row[column + i] = text
            for k in range(1, int(self.span.get("rowspan", 1))):
                self.down[at + k, column + i] = text
        self.cell = None


def html_read(text: str) -> _Html:
    reader = _Html()
    reader.feed(text)
    return reader


def html_rows(text: str) -> list[list[str]]:
    return [[row[k] for k in sorted(row)] for row in html_read(text).rows]
