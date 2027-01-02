"""A finished table with cells over several rows and columns.

merged.json is what the R package tblsave reads from a styled table. If all of it
fits into the finished table, and the files say the same as R's, then the finished
table can carry what a styled table needs. Lines and colours on titles and notes
are not compared: the writers do not print those yet.
"""

import io
import json
import re
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pdfplumber
import pytest
from readers import docx_parts, html_rows
from same import open_ended

from tabreport._formats import docx, html, pdf, rtf
from tabreport._formats.pdf_layout import lay_out
from tabreport._model import Border, Cell, Line, Look, Page, Piece, Row, Table

HERE = Path(__file__).parent / "reference"
SAME = {"font_size": "size", "font_family": "font"}
SIDES = ("top", "right", "bottom", "left")


def look_of(style):
    said = {k: v for k, v in style.items() if v is not None}
    for side in SIDES:
        kind, width, color = (
            said.pop(f"border_{side}_{x}", None) for x in ("style", "width", "color")
        )
        if kind not in (None, "none"):
            said[f"border_{side}"] = Border(kind, width, color)
        if f"padding_{side}" in said:
            said[f"pad_{side}"] = said.pop(f"padding_{side}")
    # Fails if the table says anything that a look cannot hold.
    return Look(**{SAME.get(k, k): v for k, v in said.items()})


def rows_of(part, looks, kind="body"):
    """The rows as a reader of styled tables will have to make them."""
    merge = part["merge"]
    count = len(merge)
    out = []
    for i, ids in enumerate(merge):
        cells, j = [], 0
        while j < len(ids):
            at, wide, rows = ids[j], 1, 1
            if at is not None:
                wide = ids.count(at)
                rows = sum(at in merge[k] for k in range(i, count))
                rows = 0 if i and at in merge[i - 1] else rows
            text = part["text"][i][j] if rows else ""
            look = looks[part["style"][i][j] - 1]
            if kind == "header" and look.valign is None:
                look = replace(look, valign="bottom")
            cells.append(Cell((Piece(text),) if text else (), look, wide, 0, rows))
            j += wide
        # A row stays with the next one while a cell goes on.
        on = i + 1 < count and {x for x in ids if x} & {x for x in merge[i + 1] if x}
        out.append(Row(tuple(cells), kind, keep=bool(on) and kind == "body"))
    return tuple(out)


def merged_table():
    data = json.loads((HERE / "merged.json").read_text("utf-8"))
    looks = [look_of(style) for style in data["styles"]]
    edges = [0, *data["edges"]]

    def lines(part):
        many = part["style"] if isinstance(part["style"], list) else [part["style"]]
        text = part["text"] if isinstance(part["text"], list) else [part["text"]]
        return tuple(
            Line((Piece(t),), looks[s - 1]) for t, s in zip(text, many, strict=True)
        )

    return Table(
        page=Page(font=data["font"], font_size=data["font_size"]),
        widths=tuple((b - a) / 1440 for a, b in pairwise(edges)),
        header=rows_of(data["header"], looks, "header"),
        body=rows_of(data["body"], looks),
        titles=lines(data["titles"]),
        notes=lines(data["notes"]),
    )


def test_what_the_table_holds():
    table = merged_table()
    assert [[(c.plain, c.columns, c.rows) for c in r.cells] for r in table.header] == [
        [("", 2, 2), ("Quarter", 2, 1), ("note", 1, 2)],
        [("", 2, 0), ("q1", 1, 1), ("q2", 1, 1), ("", 1, 0)],
    ]
    first = [(r.cells[0].plain, r.cells[0].rows) for r in table.body]
    assert first == [("North", 2), ("", 0), ("South", 3), ("", 0), ("", 0)]


# ---- RTF: the same meaning, whatever the order of the words ------------------


def rtf_meaning(raw):
    """Every row as cells: right edge, lines, spaces, merges, and the text."""
    colors = re.findall(r"\\red(\d+)\\green(\d+)\\blue(\d+);", raw)

    def color(found):
        return f"{found[1]}<{','.join(colors[int(found[2]) - 1])}>"

    raw = re.sub(r"(\\brdrcf|\\cf|\\clcbpat)(\d+)", color, raw)
    out = []
    for row in re.findall(r"\\trowd(.*?)\\row\n", raw, re.DOTALL):
        shapes = [
            (int(edge), frozenset(re.findall(r"\\cl[^\\]+(?:\\brdr[^\\]+)*", words)))
            for words, edge in re.findall(r"^(\\cl.*?)\\cellx(\d+)$", row, re.M)
        ]
        texts = re.findall(r"^\\pard\\plain\\intbl(.*?)\\cell$", row, re.M)
        cells = []
        for (edge, words), text in zip(shapes, texts, strict=True):
            if "\\clmrg" in words:
                cells[-1] = (edge, *cells[-1][1:])
                continue
            last = {}
            for word, value in re.findall(r"\\(fs|cf|q|b|keepn)([^\\ ]*)", text):
                last[word] = value
            plain = re.sub(r"\\[a-z]+(<.*?>|-?\d+)? ?|[{}]", "", text).strip()
            # The colour of a text that is not there says nothing.
            last = last if plain else {}
            cells.append((edge, words - {"\\clmgf"}, last, plain))
        out.append(("\\trhdr" in row, cells))
    return out


def test_rtf_says_the_same_as_r(lines_as_in_r):
    ours = rtf_meaning(open_ended(rtf.render([merged_table()]).decode("ascii")))
    theirs = (HERE / "merged.rtf").read_text().replace("\\brdrtbl", "\\brdrnone")
    theirs = rtf_meaning(theirs)
    # The titles stand before these 7 rows.
    for a, b in zip(ours[-7:], theirs[-7:], strict=True):
        assert a == b


def word_meaning(xml):
    """The rows without words that Word does not need, and without empty texts."""
    empty = r"<w:r>(<w:rPr>.{0,90}</w:rPr>)?<w:t [^>]*></w:t></w:r>"
    out = []
    for row in re.findall(r"<w:tr>.*?</w:tr>", xml)[-7:]:
        for drop in (
            r"<w:szCs [^>]*>",
            ' w:space="0"',
            '<w:vAlign w:val="top"/>',
            empty,
        ):
            row = re.sub(drop, "", row)
        out.append(row)
    return out


def test_word_says_the_same_as_r(lines_as_in_r):
    ours = docx_parts(docx.render([merged_table()]))["word/document.xml"]
    theirs = (HERE / "merged_docx/word/document.xml").read_text("utf-8")
    assert len(word_meaning(ours)) == 7
    for a, b in zip(word_meaning(ours), word_meaning(theirs), strict=True):
        assert a == b


# ---- PDF --------------------------------------------------------------------


def test_pdf_draws_no_line_through_a_merged_cell():
    table = merged_table()
    raw = pdf.render([table])
    edges = [0, *(e / 20 for e in table.edges)]
    with pdfplumber.open(io.BytesIO(raw)) as file:
        (page,) = file.pages
        words = {w["text"]: w for w in page.extract_words()}
        lines = page.lines
        fills = [r["non_stroking_color"] for r in page.rects]
    assert [len(f) for f in fills] == [3]
    x = (page.width - edges[-1]) / 2
    groups = (("North", "Keyboard", "Mouse"), ("South", "Monitor", "Stand"))
    for name, first, last in groups:
        top, bottom = words[first]["top"], words[last]["bottom"]
        assert top - 8 < words[name]["top"] < words[first]["bottom"]
        inside = [
            line
            for line in lines
            if line["top"] == line["bottom"]
            and top < line["top"] < bottom
            and line["x0"] < x + edges[1] - 1
        ]
        assert inside == []
    # Lines down the page are drawn last, so no line of a row cuts them.
    # The very last one belongs to the note at the bottom of the page.
    down = [line["x0"] == line["x1"] for line in lines[:-1]]
    assert down == sorted(down)
    assert any(down)
    # The label over q1 and q2 stands in the middle of both.
    middle = (words["Quarter"]["x0"] + words["Quarter"]["x1"]) / 2
    assert middle == pytest.approx(x + (edges[2] + edges[4]) / 2, abs=0.5)


def spanning(count, text):
    """Rows of one line beside a cell that covers all of them."""
    rows = []
    for i in range(count):
        over = Cell((Piece(text),) if i == 0 else (), rows=0 if i else count)
        rows.append(Row((over, Cell((Piece(f"r{i}"),)))))
    return tuple(rows)


def heights(body):
    table = Table(Page(font_size=10), (0.6, 2.0), body=body)
    return [[b.height for b in page] for page in lay_out(table).pages]


def test_a_tall_merged_cell_makes_its_last_row_taller():
    short = heights(spanning(3, "a"))[0]
    tall = heights(spanning(3, "a\nb\nc\nd\ne\nf"))[0]
    assert short[0] == short[1] == short[2] == tall[0] == tall[1]
    assert sum(tall) == pytest.approx(6 * 11.33, abs=0.5)


def test_rows_under_a_merged_cell_stay_on_one_page():
    plain = tuple(Row((Cell((Piece("x"),)), Cell())) for _ in range(38))
    pages = heights((*plain, *spanning(4, "a")))
    assert [len(p) for p in pages] == [38, 4]
    # More rows than a page has room for: they go on, and none is lost.
    pages = heights(spanning(100, "a"))
    assert sum(len(p) for p in pages) == 100
    assert len(pages) == 3


def test_a_cell_over_rows_in_the_view_for_a_screen():
    table = merged_table()
    view = html.fragment([table])
    long = [c for r in (*table.header, *table.body) for c in r.cells if c.rows > 1]
    assert long and view.count("rowspan=") == len(long)
    # Every row reaches the last column, and none goes over it.
    rows = html_rows(view)[: len(table.header) + len(table.body)]
    assert {len(row) for row in rows} == {len(table.widths)}
