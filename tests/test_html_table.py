"""An HTML table is read as a browser shows it."""

import base64
import struct
import sys
import zlib

import pytest

from tabular_report._css import Line
from tabular_report._html import read
from tabular_report._html_table import read_table
from tabular_report._picture import drawn, image_size


def png(width, height):
    def part(kind, data):
        check = struct.pack(">I", zlib.crc32(kind + data))
        return struct.pack(">I", len(data)) + kind + data + check

    head = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    dots = zlib.compress((b"\0" + b"\xff\0\0" * width) * height)
    return (
        b"\x89PNG\r\n\x1a\n"
        + part(b"IHDR", head)
        + part(b"IDAT", dots)
        + part(b"IEND", b"")
    )


def table(html):
    lost = []
    node = next(n for n in read(html).walk() if n.tag == "table")
    draw = lambda svg, css, style: drawn(svg, css, style, lost.append)  # noqa: E731
    return read_table(node, lost.append, draw), lost


def cell(inner, style="", tag="td"):
    """The runs of one cell and what was lost."""
    made, lost = table(
        f'<table><tr><{tag} style="{style}">{inner}</{tag}></tr></table>'
    )
    return made.rows[0].cells[0].runs, lost


def text(inner, style=""):
    return "".join(run.text for run in cell(inner, style)[0])


# ---- cells ------------------------------------------------------------------


def test_merged_cells_find_their_columns():
    made, _ = table(
        "<table><tr><td rowspan=2>a<td colspan=2>b</tr><tr><td>c<td>d</tr></table>"
    )
    assert made.count == 3
    assert [
        (c.row, c.column, c.rows, c.columns) for r in made.rows for c in r.cells
    ] == [
        *((0, 0, 2, 1), (0, 1, 1, 2)),
        *((1, 1, 1, 1), (1, 2, 1, 1)),
    ]


def test_a_cell_does_not_reach_below_its_section():
    made, _ = table("<table><thead><tr><th rowspan=5>a</thead><tbody><tr><td>b</table>")
    assert made.rows[0].cells[0].rows == 1
    assert made.rows[1].cells[0].column == 0


def test_parts_stand_in_the_order_of_a_browser():
    made, _ = table(
        "<table><tfoot><tr><td>foot</tfoot><tbody><tr><td>body</tbody>"
        "<thead><tr><th>head</thead></table>"
    )
    assert [row.part for row in made.rows] == ["thead", "tbody", "tfoot"]


def test_what_is_not_displayed_is_left_out():
    made, _ = table(
        "<table><tbody style='display:none'><tr><td>a</tbody><tbody>"
        "<tr style='display:none'><td>b</tr>"
        "<tr><td style='display:none'>c<td>d<b style='display:none'>e</b></tr></table>"
    )
    assert [[r.text for r in c.runs] for c in made.rows[0].cells] == [["d"]]
    assert len(made.rows) == 1


@pytest.mark.parametrize(
    ("style", "place"),
    [
        ("margin-left:auto;margin-right:auto", "center"),
        ("margin-left:0px;margin-right:auto", "left"),
        ("margin-left:auto;margin-right:0px", "right"),
        ("", "center"),
    ],
)
def test_the_place_of_the_table(style, place):
    made, _ = table(f'<table style="{style}"><tr><td>a</table>')
    assert made.place == place


# ---- lines ------------------------------------------------------------------


def lines(one, two, row="", root=""):
    made, _ = table(
        f'<table style="{root}"><tr style="{row}"><td style="{one}">a</td>'
        f'<td style="{two}">b</td></tr></table>'
    )
    left, right = made.rows[0].cells
    assert left.lines[1] == right.lines[3], "neighbours draw the same line"
    return left.lines


@pytest.mark.parametrize(
    ("one", "two", "wins"),
    [
        ("1px solid red", "3px solid blue", Line("solid", 2.25, "#0000FF")),
        ("2px dotted red", "2px solid blue", Line("solid", 1.5, "#0000FF")),
        ("2px solid red", "2px double blue", Line("double", 1.5, "#0000FF")),
        ("2px solid red", "2px solid blue", Line("solid", 1.5, "#FF0000")),
        ("9px solid red", "0 hidden", None),
        ("1px solid red", "2px solid transparent", Line("solid", 1.5, None)),
    ],
)
def test_the_stronger_line_is_drawn(one, two, wins):
    assert lines(f"border-right:{one}", f"border-left:{two}")[1] == wins


def test_lines_of_rows_and_of_the_table():
    top, right, _, left = lines("", "", "border-top:1px solid red", "border:2px solid")
    assert top == Line("solid", 1.5, "#000000")
    assert left == top and right is None
    assert lines("border-top:1px solid blue", "", "border-top:1px solid red")[
        0
    ] == Line("solid", 0.75, "#0000FF")


def test_a_box_that_fills_its_cell_gives_its_line():
    made, _ = table(
        '<table><tr><td style="padding:4px"><span style="display:inline-block;'
        'padding:4px;border-bottom:2px solid red">a</span></table>'
    )
    one = made.rows[0].cells[0]
    assert made.rows[0].inset
    assert one.lines[2] == Line("solid", 1.5, "#FF0000")
    assert one.pads == (6, 6, 6, 6)


# ---- text -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("inner", "shown"),
    [
        ("  a \n  b  ", "a b"),
        ("<b>a </b> b", "a b"),
        ("a<br>b", "a\nb"),
        ("a <br> b<br>", "a\nb"),
        ("<p>a</p><p>b</p>", "a\nb"),
        ("<div><div>a</div></div>b", "a\nb"),
        ("a<!-- no --><script>no</script><style>no</style>", "a"),
        ("&lt;b&gt; &amp;&nbsp;c", "<b> &\u00a0c"),
        ("<ul><li>a<li>b</ul>", f"{chr(160) * 5}\u2022 a\n{chr(160) * 5}\u2022 b"),
        ("<ol><li>a</li><li>b</li></ol>", f"{chr(160) * 5}1. a\n{chr(160) * 5}2. b"),
        ("a</i></div>b", "ab"),
        ("<span style='display:inline-block'>a</span> b", "a b"),
        ("<span style='display:block'>a</span>b", "a\nb"),
        ("<div style='display:flex'><div>a</div><div>b</div></div>", "a b"),
        ("<div style='display:inline'>a</div>b", "ab"),
    ],
)
def test_white_space_and_lines(inner, shown):
    assert text(inner) == shown


def test_white_space_that_is_kept():
    assert text("a  b\nc", "white-space:pre") == "a  b\nc"


def test_letters():
    assert text("aB c", "text-transform:uppercase") == "AB C"
    assert text("AB", "text-transform:lowercase") == "ab"
    assert text("it's a day", "text-transform:capitalize") == "It's A Day"
    big, small = cell("Ab", "font-variant:small-caps;font-size:10pt")[0]
    assert (big.text, big.style.size) == ("A", 10)
    assert (small.text, small.style.size) == ("B", 8)


def test_raised_and_lowered():
    runs, _ = cell(
        "a<sup>b</sup><sub>c</sub><span style='vertical-align:4px'>d</span>"
        "<span style='vertical-align:sub'>e</span>"
    )
    assert [run.script for run in runs] == [None, "super", "sub", "super", "sub"]


def test_links():
    runs, lost = cell(
        "<a href='https://a.b/c'>x</a><a href='javascript:no()'>y</a><a>z</a>"
        "<a href='mailto:a@b.c'>m</a>"
    )
    assert [run.link for run in runs] == ["https://a.b/c", None, None, "mailto:a@b.c"]
    assert [run.style.underline for run in runs] == [True, True, False, True]
    assert lost == ["the target of the link 'javascript:no()'"]


def test_hidden_text_leaves_its_room():
    # great_tables lines numbers up with such text.
    assert text("1<span style='visibility:hidden'>.0</span>") == "1\u2007\u2007"
    assert cell("<span style='visibility:hidden'>.0</span>")[0] == []


def test_a_button_keeps_the_space_beside_its_text():
    button = "display:inline-block;padding:0 8px;background-color:red"
    shown = text(f"a <span style='{button}'>b</span> c")
    assert shown == "a \u00a0\u00a0b\u00a0\u00a0 c"
    assert text(f"a <span style='{button[:35]}'>b</span> c") == "a b c"


def test_parts_of_a_web_page_are_named():
    runs, lost = cell("a<button>press</button><input>")
    assert [run.text for run in runs] == ["a"]
    assert lost == ["a part of a web page, <button>", "a part of a web page, <input>"]


# ---- pictures ---------------------------------------------------------------


def address(data, kind="png"):
    return f"data:image/{kind};base64,{base64.b64encode(data).decode()}"


def test_a_mass_number_above_an_atomic_number():
    # So great_tables writes the numbers of an isotope.
    pair = (
        "<span style='display:inline-block;font-size:60%;vertical-align:-0.25em;'>"
        "14<br>6</span>C"
    )
    runs = cell(pair)[0]
    assert [(r.text, r.script) for r in runs] == [
        *(("14", "super"), ("6", "sub"), ("C", None)),
    ]
    assert {r.style.size for r in runs} == {runs[-1].style.size}
    level = pair.replace("vertical-align:-0.25em;", "")
    assert text(level) == "14\n6C"


def test_text_that_may_not_wrap_has_spaces_that_do_not():
    assert text("a b <span style='white-space:nowrap'>c d </span>") == "a b c\u00a0d"
    assert text("c d", "white-space:nowrap") == "c d"


def test_a_picture_and_its_size():
    data = png(40, 20)
    for size, points in [
        ("", (30, 15)),
        ("width=20", (15, 7.5)),
        ("style='height:1in'", (144, 72)),
        ("width=8 height=8", (6, 6)),
        ("style='width:100%'", (30, 15)),
    ]:
        runs, lost = cell(f"<img alt='A dot' src='{address(data)}' {size}>")
        image = runs[0].image
        assert (image.data, image.alt, lost) == (data, "A dot", [])
        assert (image.width, image.height) == points, size


def test_the_size_of_a_jpeg():
    head = b"\xff\xd8\xff\xe0\0\x04ab\xff\xc2\0\x11\x08\0\x0a\0\x14" + b"\0" * 9
    assert image_size(head) == (20, 10)
    assert image_size(b"\xff\xd8\xff") is None
    assert image_size(b"GIF89a") is None


def test_pictures_that_are_not_inside_are_named_and_never_loaded():
    runs, lost = cell(
        "a<img src='https://a.b/c.png'><img src='/etc/passwd'>"
        "<img src='data:image/gif;base64,AAAA'><img src='data:image/png;base64,A'>"
    )
    assert [run.text for run in runs] == ["a"]
    assert lost == [
        "the picture 'https://a.b/c.png', which is not inside the table",
        "the picture '/etc/passwd', which is not inside the table",
        "the picture 'data:image/gif;base64', which is not inside the table",
        "a picture that cannot be read",
    ]


CHART = (
    '<svg viewBox="0 0 40 20" style="width:4em;color:red" aria-label="A chart">'
    '<linearGradient id="g"/><rect width="40" height="20" fill="currentColor"/></svg>'
)


def dots(data):
    """The colours of a PNG, read by another program."""
    import io

    from PIL import Image

    return Image.open(io.BytesIO(data)).convert("RGBA")


def test_a_drawing_becomes_a_picture():
    image = cell(CHART, "font-size:10pt")[0][0].image
    assert (image.width, image.height, image.alt) == (40, 20, "A chart")
    seen = dots(image.data)
    assert seen.size == (167, 83)
    assert seen.getpixel((80, 40)) == (255, 0, 0, 255)


def test_a_drawing_takes_the_colour_of_the_text_around_it():
    image = cell(CHART.replace("color:red", ""), "color:blue")[0][0].image
    assert dots(image.data).getpixel((80, 40)) == (0, 0, 255, 255)


def test_the_size_of_a_drawing_without_a_box():
    image = cell('<svg width="40" height="20"><rect width="40" height="20"/></svg>')[0]
    seen = dots(image[0].image.data)
    assert (image[0].image.width, image[0].image.height) == (30, 15)
    assert seen.getpixel((seen.width - 2, seen.height - 2)) == (0, 0, 0, 255)


def test_a_drawing_given_as_an_address():
    whole = CHART.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"')
    runs, _ = cell(f"<img src='{address(whole.encode(), 'svg+xml')}'>")
    assert runs[0].image.width == 48


@pytest.mark.parametrize("box", ['viewBox="0 0 40 20"', ""])
def test_a_drawing_keeps_its_shape_when_one_side_is_set(box):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20" {box}></svg>'
    place = address(svg.encode(), "svg+xml")
    for style, points in [("height:2em", (48, 24)), ("width:1in", (72, 36))]:
        image = cell(f"<img style='{style}' src='{place}'>")[0][0].image
        assert (image.width, image.height) == points


def test_a_drawing_opens_no_file(tmp_path):
    (tmp_path / "a.png").write_bytes(png(4, 4))
    svg = (
        f'<svg viewBox="0 0 4 4"><image width="4" height="4" '
        f'href="{tmp_path / "a.png"}"/></svg>'
    )
    seen = dots(cell(svg)[0][0].image.data)
    assert seen.getextrema()[3] == (0, 0)


def test_a_damaged_drawing_is_named():
    runs, lost = cell("a<svg viewBox='0 0 4 4'><rect</svg>")
    assert [run.text for run in runs] == ["a"]
    assert lost == ["a drawing (SVG) that cannot be read"]


def test_without_resvg_a_drawing_is_named(monkeypatch):
    monkeypatch.setitem(sys.modules, "resvg_py", None)
    runs, lost = cell("a" + CHART)
    assert [run.text for run in runs] == ["a"]
    assert "install 'resvg-py'" in lost[0]
