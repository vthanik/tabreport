"""What the finished table can hold beyond the tables made so far."""

import io
import zipfile

import pandas as pd
import pytest
from readers import docx_parts, pdf_lines

import tabreport as tr
from tabreport._formats import docx, pdf, rtf
from tabreport._model import Border, Cell, Line, Look, Page, Piece, Row, Table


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


BLUE = Border("solid", 0.5, "#0000FF")


def column_headers(**more):
    """Two labels side by side, each with a line below it."""
    look = Look(align="center", pad_bottom=3, border_bottom=BLUE, **more)
    cells = [Cell((Piece(text),), look, 2) for text in ("Alone", "Together")]
    return Table(Page(), (1.0,) * 4, header=(Row(tuple(cells), "spanner"),))


def test_the_lines_below_two_labels_do_not_touch():
    """The line of a cell runs into the next cell, that of a paragraph does not."""
    text = rtf.render([column_headers()]).decode()
    assert "\\clbrdrb\\brdrs" not in text
    assert text.count("\\brdrb\\brdrs\\brdrw10\\brsp60\\brdrcf1") == 2
    assert "\\clpadb0\\" in text
    word = docx_parts(docx.render([column_headers()]))["word/document.xml"]
    line = 'w:val="single" w:sz="4" w:color="0000FF"'
    assert f'<w:pBdr><w:bottom w:space="3" {line}/></w:pBdr>' in word
    assert word.count("<w:pBdr>") == 2
    assert "tcBorders" not in word
    assert '<w:bottom w:w="0" w:type="dxa"/>' in word


def test_the_lines_below_labels_stand_at_one_height():
    look = Look(pad_bottom=3, border_bottom=BLUE)
    cells = [Cell((Piece(text),), look, 2) for text in ("One", "Two\nlines")]
    one = Table(Page(), (1.0,) * 4, header=(Row(tuple(cells), "spanner"),))
    assert rtf.render([one]).decode().count("\\clvertalb") >= 2
    word = docx_parts(docx.render([one]))["word/document.xml"]
    assert word.count('<w:vAlign w:val="bottom"/>') == 2


@pytest.mark.parametrize("more", [{"border_left": BLUE}, {"rotate": 90}])
def test_a_line_below_a_label_that_stays_with_the_cell(more):
    """It meets a line between the columns, and turned text has no line below it."""
    text = rtf.render([column_headers(**more)]).decode()
    assert "\\clbrdrb\\brdrs" in text
    assert "\\brdrb\\" not in text.replace("\\clbrdrb", "")
    word = docx_parts(docx.render([column_headers(**more)]))["word/document.xml"]
    assert "pBdr" not in word
    assert "tcBorders" in word


def test_a_large_space_above_the_line_of_a_label():
    """Word knows no more than 31 pt between a text and its line."""
    look = Look(pad_bottom=40, border_bottom=BLUE)
    one = Table(Page(), (1.0,), header=(Row((Cell((Piece("x"),), look),), "spanner"),))
    word = docx_parts(docx.render([one]))["word/document.xml"]
    assert 'w:space="31"' in word
    assert '<w:bottom w:w="160"' in word
    assert 'w:after="20"' in word
    assert "\\brsp620" in rtf.render([one]).decode()


def test_a_word_table_has_its_title_as_alternative_text() -> None:
    out = io.BytesIO()
    report = tr.Report(pd.DataFrame({"a": ["1"]}))
    report.title("Table 1", 'Age & "sex"').save(out, format="docx")
    xml = zipfile.ZipFile(out).read("word/document.xml").decode()
    assert '<w:tblCaption w:val="Table 1 Age &amp; &quot;sex&quot;"/></w:tblPr>' in xml
    report.save(out := io.BytesIO(), format="docx")
    assert "tblCaption" not in zipfile.ZipFile(out).read("word/document.xml").decode()
