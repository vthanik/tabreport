"""Where the titles and the label of a page stand, above a table of any width."""

import re
from xml.etree import ElementTree

import pandas as pd
import pytest
from readers import docx_parts, pdf_lines, pdf_words, unmarked

import tabreport as tr
from tabreport._model import Look, Page, Table

LONG = "Sales by product in all shops of the northern region"
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
# A letter page on its side has 9 in between its margins of 1 in.
PAGE = 9 * 1440


def narrow(rows=2):
    data = pd.DataFrame({"product": [f"P-{i:02}" for i in range(1, rows + 1)]})
    data["units"] = range(100, 100 + rows)
    return tr.Report(data).title("Table 1", LONG)


def rows_of_word(raw):
    """Each row of the table: where it begins and ends, its text, and if it repeats.

    Worked out from the grid, as a program that reads the file does.
    """
    xml = ElementTree.fromstring(docx_parts(raw)["word/document.xml"])
    table = xml.find(f".//{WORD}tbl")

    def number(element, path, name="val"):
        found = element.find("/".join(WORD + part for part in path.split("/")))
        return 0 if found is None else int(found.get(WORD + name))

    grid = [int(c.get(f"{WORD}w")) for c in table.iter(f"{WORD}gridCol")]
    place = table.find(f"{WORD}tblPr/{WORD}jc").get(f"{WORD}val")
    free = {"left": 0, "center": 0.5, "right": 1}[place] * (PAGE - sum(grid))
    begin = number(table, "tblPr/tblInd", "w") + free
    out = []
    for row in table.iter(f"{WORD}tr"):
        before, after = (number(row, f"trPr/grid{s}") for s in ("Before", "After"))
        spans = [number(c, "tcPr/gridSpan") or 1 for c in row.iter(f"{WORD}tc")]
        assert before + sum(spans) + after == len(grid)
        assert number(row, "trPr/wBefore", "w") == sum(grid[:before])
        assert number(row, "trPr/wAfter", "w") == sum(grid[len(grid) - after :])
        wide = sum(number(c, "tcPr/tcW", "w") for c in row.iter(f"{WORD}tc"))
        assert wide == sum(grid[before : before + sum(spans)])
        start = begin + sum(grid[:before])
        text = "".join(t.text or "" for t in row.iter(f"{WORD}t"))
        repeats = row.find(f"{WORD}trPr/{WORD}tblHeader") is not None
        out.append((start, start + wide, text, repeats))
    return out


def rows_of_rtf(raw):
    """The same, from the words of each row of an RTF file."""
    out = []
    for row in re.findall(
        r"\\trowd(.*?)\\row\n", unmarked(raw.decode("ascii")), re.DOTALL
    ):
        edges = [int(x) for x in re.findall(r"\\cellx(\d+)", row)]
        left = re.search(r"\\trleft(\d+)", row)
        place = re.search(r"\\trq([lcr])", row)[1]
        start = int(left[1]) if left else 0
        start += {"l": 0, "c": 0.5, "r": 1}[place] * (PAGE - edges[-1])
        end = start + edges[-1] - (int(left[1]) if left else 0)
        text = " ".join(re.findall(r"(?<= )[^\\{}\n]+(?=}?\\cell\n)", row))
        out.append((start, end, text, "\\trhdr" in row))
    return out


ROWS = {"docx": rows_of_word, "rtf": rows_of_rtf}


def places(raw, page=0):
    return {w["text"]: w for w in pdf_words(raw)[page]}


# ---- PDF ----------------------------------------------------------------------


def test_a_long_title_uses_the_free_width_of_the_page(made):
    at = places(made(narrow(), "pdf"))
    assert at["Sales"]["top"] == at["region"]["top"]
    middle = (at["Sales"]["x0"] + at["region"]["x1"]) / 2
    assert middle == pytest.approx(11 * 72 / 2, abs=0.1)
    one = tr.Report(pd.DataFrame({"a": ["only"]})).title("A title longer than it")
    assert pdf_lines(made(one, "pdf"))[0][0] == "A title longer than it"


def test_the_label_of_a_page_stands_in_one_line(made):
    data = pd.DataFrame({"TRT": ["Placebo", "Drug"], "t": ["x", "y"]})
    report = tr.Report(data, pages="TRT").column_headers(n={"Placebo": 86, "Drug": 9})
    raw = made(report, "pdf")
    assert [p[0] for p in pdf_lines(raw)] == ["TRT: Placebo (N=86)", "TRT: Drug (N=9)"]
    at = places(raw)
    assert at["TRT:"]["x0"] == pytest.approx(at["x"]["x0"], abs=0.1)


@pytest.mark.parametrize("align", ["left", "center", "right"])
@pytest.mark.parametrize("place", ["left", "center", "right"])
def test_a_title_keeps_to_its_side_of_the_table(made, align, place):
    report = narrow().title(align=align).page(align=place)
    at = places(made(report, "pdf"))
    title = at["Sales"]["x0"], at["region"]["x1"]
    table = at["product"]["x0"], at["units"]["x1"]
    assert at["Sales"]["top"] == at["region"]["top"]
    if align == "center":  # always in the middle of the page
        assert sum(title) / 2 == pytest.approx(11 * 72 / 2, abs=0.1)
    elif align == "left" and place != "right":
        assert title[0] == pytest.approx(table[0], abs=0.1)
    elif align == "right" and place != "left":
        assert title[1] == pytest.approx(at["units"]["x1"], abs=6)
    else:  # There is no room beside the table, so it has half of the page.
        side, sign = (0, 1) if align == "left" else (1, -1)
        assert title[side] == pytest.approx(11 * 72 / 2 + sign * 5.4, abs=0.1)


def test_a_title_longer_than_the_page_breaks_at_the_margins(made):
    report = narrow().title(" ".join(["word"] * 60))
    words = [w for w in pdf_words(made(report, "pdf"))[0] if w["text"] == "word"]
    assert len({round(w["top"]) for w in words}) == 3
    assert min(w["x0"] for w in words) < 100 and max(w["x1"] for w in words) > 692
    assert min(w["x0"] for w in words) >= 72 and max(w["x1"] for w in words) <= 720


def test_the_rows_of_every_page_count_the_lines_of_the_wider_title(made):
    # In the width of the table, the two long ones would need several lines each.
    report = narrow(90).title("Table 1", LONG, f"{LONG} and the other ones")
    pages = pdf_lines(made(report, "pdf"))
    assert all(f"{LONG} and the other ones" in page for page in pages)
    alone = pdf_lines(made(narrow(90).title("A", "B", "C"), "pdf"))
    assert [len(page) for page in pages] == [len(page) for page in alone]


# ---- Word and RTF -------------------------------------------------------------


@pytest.mark.parametrize("kind", ["docx", "rtf"])
def test_a_title_is_a_wider_row_that_repeats_on_every_page(made, kind):
    rows = ROWS[kind](made(narrow(60), kind))
    titles = [row for row in rows if row[2] in ("Table 1", LONG)]
    assert [(round(a), round(b)) for a, b, _, _ in titles] == [(0, PAGE)] * 2
    head = [repeats for *_, repeats in rows]
    assert head == sorted(head, reverse=True) and all(r[3] for r in titles)
    body = {(round(a), round(b)) for a, b, _, repeats in rows if not repeats}
    ((start, end),) = body
    assert start > 4000 and start + end == pytest.approx(PAGE, abs=1)


@pytest.mark.parametrize("kind", ["docx", "rtf"])
@pytest.mark.parametrize("align", ["left", "center", "right"])
@pytest.mark.parametrize("place", ["left", "center", "right"])
def test_word_and_rtf_put_a_title_where_a_pdf_does(made, kind, align, place):
    report = narrow().title(align=align).page(align=place)
    at = places(made(report, "pdf"))
    rows = ROWS[kind](made(report, kind))
    ((start, end, *_),) = [row for row in rows if row[2] == LONG]
    title = at["Sales"]["x0"] - 72, at["region"]["x1"] - 72
    # A cell leaves 5.4 pt on each side of its text.
    left, right = start / 20 + 5.4, end / 20 - 5.4
    if align == "left":
        assert title[0] == pytest.approx(left, abs=0.1)
    elif align == "right":
        assert title[1] == pytest.approx(right, abs=0.1)
    else:
        assert sum(title) / 2 == pytest.approx((left + right) / 2, abs=0.1)
    table = at["product"]["x0"] - 72
    assert table == pytest.approx(rows[-1][0] / 20 + 5.4, abs=0.1)


def test_no_column_of_the_grid_stands_empty_in_all_rows(made):
    """Word moves the rows of such a table to the side."""
    for align, place in (("left", "center"), ("left", "right"), ("right", "left")):
        raw = made(narrow().title(align=align).page(align=place), "docx")
        starts = [int(row[0]) for row in rows_of_word(raw)]
        xml = docx_parts(raw)["word/document.xml"]
        assert f'<w:tblInd w:w="{min(starts)}" w:type="dxa"/>' in xml
        first = "".join(re.findall("<w:tr>.*?</w:trPr>", xml))
        assert first.count("<w:tr>") > first.count("<w:gridBefore")


@pytest.mark.parametrize("kind", ["docx", "rtf"])
def test_a_page_label_is_a_wider_row_too(made, kind):
    data = pd.DataFrame({"R": ["EU"], "t": ["x"]})
    rows = ROWS[kind](made(tr.Report(data, pages="R"), kind))
    ((start, end, _, repeats),) = [row for row in rows if row[2] == "R: EU"]
    assert repeats and round(start) == round(rows[-1][0]) and end == PAGE


# ---- a table as wide as the page ----------------------------------------------


@pytest.mark.parametrize("columns", [3, 6, 7])
@pytest.mark.parametrize("kind", ["pdf", "docx", "rtf", "html"])
def test_nothing_changes_above_a_table_as_wide_as_the_page(made, kind, columns):
    wide = pd.DataFrame({f"column {i}": ["a long text"] for i in range(columns)})
    raw = made(tr.Report(wide).title("Table 1", LONG).page(width="100%"), kind)
    if kind == "pdf":
        at = places(raw)
        middle = (at["Sales"]["x0"] + at["region"]["x1"]) / 2
        assert middle == pytest.approx(11 * 72 / 2, abs=0.1)
    elif kind == "docx":
        xml = docx_parts(raw)["word/document.xml"]
        assert "gridBefore" not in xml and "tblInd" not in xml
        assert '<w:jc w:val="center"/><w:tblBorders>' in xml
    elif kind == "rtf":
        assert b"\\trleft" not in raw
    else:
        assert b"<caption" in raw and b"display:grid" not in raw


# ---- HTML ---------------------------------------------------------------------


def test_html_has_the_titles_beside_and_above_the_table(made):
    page = made(narrow().title(align="left"), "html").decode()
    assert "<caption" not in page and 'aria-label="Table 1 Sales by' in page
    assert page.index(LONG + "</div>") < page.index("<table")
    title = re.search(r'<div style="([^"]*)">' + LONG, page)[1]
    # As wide as the screen or less, from the left edge of the table.
    assert "grid-column:2/4" in title and ";width:100%;max-width:" in title
    centred = made(narrow(), "html").decode()
    title = re.search(r'<div style="([^"]*)">' + LONG, centred)[1]
    assert "grid-column:1/4" in title and "max-width:9in" in title


def test_the_titles_of_parts_beside_each_other_do_not_touch(made):
    parts = tr.one_page([[narrow(), narrow()], narrow()]).title("All")
    words = pdf_words(made(parts, "pdf"))[0]
    second = [w for w in words if w["text"] == "P-01"][1]
    sales = [w for w in words if w["text"] == "Sales"]
    assert len(sales) == 3
    region = [w for w in words if w["text"] == "region"]
    assert sales[2]["top"] == region[2]["top"] and sales[0]["top"] < region[0]["top"]
    assert region[0]["x1"] < second["x0"]


def test_a_figure_leaves_room_for_the_titles_of_the_parts_above_it(made, plot):
    """Their height is that of the lines in their own width, and not in the page's."""
    parts = narrow().title(LONG, LONG, LONG), narrow().title(LONG, LONG)
    page = tr.one_page([parts, tr.Report(plot)])
    words = pdf_words(made(page, "pdf"))  # It stops if the parts are too high.
    assert len(words) == 1


def test_lines_break_in_word_where_they_do_in_a_pdf(made):
    """The title has the same space at its sides as every other cell."""
    xml = unmarked(docx_parts(made(narrow(), "docx"))["word/document.xml"])
    (cell,) = re.findall(f"<w:tcPr>(?:(?!<w:tcPr>).)*{LONG}", xml)
    assert '<w:left w:w="108" w:type="dxa"/><w:right w:w="108"' in cell


def test_a_table_wider_than_the_page_keeps_its_titles():
    wide = Table(page=Page(), widths=(6.0, 4.0))
    for align in ("left", "center", "right"):
        assert wide.title_room(Look(align=align)) == (0, 14400)
    # 7 rounded columns of a full page can be a little less than the page.
    almost = Table(page=Page(), widths=((9 - 0.001) / 7,) * 7)
    assert almost.title_room(Look(align="left")) == (almost.start, PAGE - 1)
    small = Table(page=Page(), widths=(1.0,))
    assert small.title_room(Look(align="center")) == (0, PAGE)
