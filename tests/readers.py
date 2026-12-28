"""Read the written files back without any code of the package."""

import io
import re
import zipfile

import docx
import pdfplumber


def rtf_rows(raw: bytes) -> list[list[str]]:
    """The text of every table row of an RTF file."""
    text = raw.decode("ascii")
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
        return {n: archive.read(n).decode("utf-8") for n in archive.namelist()}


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
