"""What the finished table can hold beyond the tables made so far."""

import pytest
from readers import docx_parts, pdf_lines

from tabular_report._formats import docx, pdf, rtf
from tabular_report._model import Border, Cell, Line, Look, Page, Piece, Row, Table


def table(cell, *more, **settings):
    cells = (cell, *more)
    return Table(Page(), (1.5,) * len(cells), body=(Row(cells),), **settings)


STYLES = {
    "solid": ("brdrs", "single"),
    "dashed": ("brdrdash", "dashed"),
    "dotted": ("brdrdot", "dotted"),
    "double": ("brdrdb", "double"),
    "dashdot": ("brdrdashd", "dotDash"),
}


@pytest.mark.parametrize("style", STYLES)
def test_borders(style):
    red = Border(style, 1.0, "#FF0000")
    one = table(Cell((Piece("x"),), Look(border_left=red, border_right=red)))
    in_rtf, in_word = STYLES[style]
    text = rtf.render([one]).decode()
    assert f"\\clbrdrl\\{in_rtf}\\brdrw20\\brdrcf1" in text
    assert "{\\colortbl;\\red255\\green0\\blue0;}" in text
    word = docx_parts(docx.render([one]))["word/document.xml"]
    assert f'<w:left w:val="{in_word}" w:sz="8" w:color="FF0000"/>' in word
    assert pdf_lines(pdf.render([one])) == [["x"]]


def test_a_second_font_and_size():
    one = table(Cell((Piece("x"),), Look(font="Arial", size=12.0, strike=True)))
    text = rtf.render([one]).decode()
    assert "{\\f2\\fswiss\\fprq2 Arial" in text
    assert "\\strike \\fs24 \\f2 x\\cell" in text
    word = docx_parts(docx.render([one]))["word/document.xml"]
    assert '<w:rFonts w:ascii="Arial"' in word
    assert '<w:strike/><w:sz w:val="24"/>' in word


@pytest.mark.parametrize("valign", ["top", "middle", "bottom"])
def test_vertical_place(valign):
    tall = Cell((Piece("a\nb\nc"),))
    one = table(tall, Cell((Piece("x"),), Look(valign=valign)))
    (lines,) = pdf_lines(pdf.render([one]))
    assert lines.index("abc"[["top", "middle", "bottom"].index(valign)] + " x") >= 0


def test_the_same_link_twice_is_kept_once_and_places_inside_work():
    link = Piece("a", link='https://example.org/?a=1&b="2"')
    inside = Piece("b", link="#place")
    parts = docx_parts(docx.render([table(Cell((link, inside, link)))]))
    assert parts["word/_rels/document.xml.rels"].count("example.org") == 1
    assert '<w:hyperlink w:anchor="place">' in parts["word/document.xml"]
    text = rtf.render([table(Cell((link, inside)))]).decode()
    assert 'HYPERLINK "https://example.org/?a=1&b=%222%22"' in text


def test_links_in_notes_have_their_own_part():
    note = Line((Piece("a", link="https://example.org"),))
    parts = docx_parts(docx.render([table(Cell((Piece("x"),)), notes=(note,))]))
    assert "example.org" in parts["word/_rels/footer1.xml.rels"]
    assert "example.org" not in parts["word/_rels/document.xml.rels"]


def test_a_space_that_no_look_carries_is_kept():
    one = table(Cell((Piece("a", Look(bold=True)), Piece(" "), Piece("b"))))
    assert "{\\b a} b\\cell" in rtf.render([one]).decode()
    assert pdf_lines(pdf.render([one])) == [["a b"]]


def test_letters_have_room_below_them_in_word():
    """1 pt of the space below the text belongs to the paragraph, not the cell."""
    text = (Piece("g"),)
    for look, after, below in (
        (Look(pad_bottom=3), 20, 40),
        (Look(pad_bottom=0.5), 10, 0),
        (Look(pad_bottom=0), 0, 0),
        # Turned text has its last line at the side.
        (Look(pad_bottom=3, rotate=90), 0, 60),
    ):
        one = table(Cell(text, look))
        in_rtf = rtf.render([one]).decode()
        assert f"\\clpadb{below}\\" in in_rtf
        assert ("\\sa" in in_rtf) == bool(after)
        assert not after or f"\\sa{after}" in in_rtf
        word = docx_parts(docx.render([one]))["word/document.xml"]
        word = word if isinstance(word, str) else word.decode()
        assert f'<w:bottom w:w="{below}"' in word
        assert ('w:after="' in word) == bool(after)
        assert not after or f'w:after="{after}"' in word
        quarto = docx.fragment([one])
        assert f'<w:spacing w:before="0" w:after="{after}"' in quarto
