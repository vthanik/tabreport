"""A finished table goes into a Word document of the user."""

import io
import zipfile

import docx
import matplotlib
import pandas as pd
import pytest
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

import tabular_report as tr

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def report(title="Table 1", **page):
    data = pd.DataFrame({"row": ["Age", "Sex"], "all": ["75.2", "86"]})
    made = tr.Report(data).title(title).footnote("Source: ADSL.")
    return made.page(**page) if page else made


def article(*texts):
    document = docx.Document()
    for text in texts:
        document.add_paragraph(text)
    return document


def order(document):
    """The parts of the text: a paragraph as its text, a table as its title."""
    out = []
    for one in document.iter_inner_content():
        table = not hasattr(one, "text")
        out.append([one.cell(1, 0).text] if table else one.text)
    return out


def width(table):
    """Inches."""
    return int(table._tbl.tblPr.find(qn("w:tblW")).get(qn("w:w"))) / 1440


def reopened(document):
    file = io.BytesIO()
    document.save(file)
    return docx.Document(file)


def test_a_table_takes_the_place_of_its_mark():
    document = article("Before", " [Table 1] ", "After")
    assert report().to_docx(document, at="[Table 1]") is document
    assert order(document) == ["Before", ["Table 1"], "", "After"]
    cells = [row.cells[0].text for row in document.tables[0].rows]
    assert cells[-1] == "Source: ADSL."
    assert "Age" in cells


def test_a_mark_in_several_runs_is_found():
    document = article("")
    for part in ("[Ta", "ble", " 1]"):
        document.paragraphs[0].add_run(part)
    report().to_docx(document, at="[Table 1]")
    assert len(document.tables) == 1


def test_without_a_place_a_table_goes_to_the_end():
    document = article("Text")
    report("First").to_docx(document)
    report("Second").to_docx(document)
    # Word asks for a paragraph after a table, and between two of them.
    assert order(document) == ["Text", ["First"], "", ["Second"], ""]
    ready = article("Text", "", "More")  # There is room already.
    report().to_docx(ready, at=ready.paragraphs[0])
    assert order(ready) == ["Text", ["Table 1"], "", "More"]
    empty = docx.Document()
    report().to_docx(empty)
    assert order(empty) == [["Table 1"], ""]


def test_a_table_goes_below_a_paragraph():
    document = article("One", "Two")
    report().to_docx(document, at=document.paragraphs[0])
    assert order(document) == ["One", ["Table 1"], "", "Two"]


def test_two_marks_that_touch_stay_two_tables():
    document = article("[Table 1]", "[Table 2]")
    report("First").to_docx(document, at="[Table 1]")
    report("Second").to_docx(document, at="[Table 2]")
    assert order(document) == [["First"], "", ["Second"], ""]


def test_a_mark_below_a_table_of_the_document_does_not_join_them():
    document = docx.Document()
    document.add_table(2, 1).cell(1, 0).text = "Mine"
    document.add_paragraph("[Table 1]")
    report().to_docx(document, at="[Table 1]")
    assert order(document) == [["Mine"], "", ["Table 1"], ""]


@pytest.mark.parametrize(
    ("at", "says"),
    [
        ("[Table 9]", "no paragraph"),
        ("[Table 1]", "2 paragraphs"),
        ("[Table 2]", "part of a longer paragraph"),
        ("[Table 3]", "inside a table"),
        (" ", "empty text"),
        (3, "at= is a int"),
    ],
)
def test_a_wrong_place_stops_and_changes_nothing(at, says):
    document = article("[Table 1]", "[Table 1]", "See [Table 2] here")
    document.add_table(1, 1).cell(0, 0).text = "[Table 3]"
    before = document.element.xml
    with pytest.raises(tr.TabularReportError, match=says):
        report().to_docx(document, at=at)
    assert document.element.xml == before


def test_a_paragraph_of_another_document_stops():
    with pytest.raises(tr.TabularReportError, match="not a paragraph in the text"):
        report().to_docx(article("a"), at=article("b").paragraphs[0])


def test_a_file_name_is_not_a_document():
    with pytest.raises(tr.TabularReportError, match=r"docx\.Document\('article\.docx'"):
        report().to_docx("article.docx")


def test_a_table_is_as_wide_as_the_text_where_it_stands():
    data = pd.DataFrame(
        {f"c{i}": ["a long text that needs much more room"] for i in range(4)}
    )
    many = tr.Report(data)
    document = article("[A]")
    document.sections[0].left_margin = document.sections[0].right_margin = Inches(1)
    turned = document.add_section(WD_SECTION.NEW_PAGE)
    turned.orientation = WD_ORIENT.LANDSCAPE
    turned.page_width, turned.page_height = Inches(11), Inches(8.5)
    document.add_paragraph("[B]")
    two = document.add_section(WD_SECTION.CONTINUOUS)
    columns = two._sectPr.find(qn("w:cols"))
    columns.set(qn("w:num"), "2")
    columns.set(qn("w:space"), "720")
    document.add_paragraph("[C]")
    for mark in ("[A]", "[B]", "[C]"):
        many.to_docx(document, at=mark)
    assert [round(width(one), 2) for one in document.tables] == [6.5, 9.0, 4.25]
    assert len(document.sections) == 3


def test_a_mark_that_ends_a_section_keeps_the_section():
    document = article("Text", "[Table 1]")
    section = document.sections[0]._sectPr
    copy = docx.oxml.parse_xml(docx.oxml.xmlchemy.serialize_for_reading(section))
    document.paragraphs[1]._p.get_or_add_pPr().append(copy)
    document.add_paragraph("Next")
    report().to_docx(document, at="[Table 1]")
    assert len(document.sections) == 2
    assert order(document) == ["Text", ["Table 1"], "", "Next"]


def test_the_document_keeps_its_own_page_header():
    document = article("Text")
    document.sections[0].header.paragraphs[0].text = "My journal"
    report(page_header={"left": "Protocol"}).to_docx(document)
    again = reopened(document)
    assert again.sections[0].header.paragraphs[0].text == "My journal"
    assert "Protocol" not in again.element.xml


def test_the_look_of_the_document_does_not_reach_the_table():
    document = article("[Table 1]")
    normal = document.styles["Normal"]
    normal.font.size = Pt(14)
    normal.paragraph_format.first_line_indent = Inches(0.5)
    normal.paragraph_format.space_after = Pt(12)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    report().to_docx(document, at="[Table 1]")
    table = document.tables[0]._tbl
    asked = ("w:spacing", "w:ind", "w:jc", "w:rPr")
    paragraphs = [*table.iter(qn("w:p"))]
    assert len(paragraphs) > 6
    for one in paragraphs:
        inside = [child.tag for child in one.pPr]
        assert [tag for tag in inside if tag in map(qn, asked)] == [
            qn(tag) for tag in asked if tag != "w:jc" or qn(tag) in inside
        ]
        assert one.pPr.find(qn("w:ind")).get(qn("w:firstLine")) == "0"
        assert one.pPr.find(qn("w:rPr")).find(qn("w:sz")).get(qn("w:val")) == "18"
    props = [child.tag for child in table.tblPr]
    names = ("w:tblBorders", "w:tblLayout", "w:tblCellMar", "w:tblLook")
    assert props[-4:] == [qn(name) for name in names]


def test_titles_and_headings_stay_with_the_rows_below():
    document = article("[Table 1]")
    report().to_docx(document, at="[Table 1]")
    kept = [
        any(p.pPr.find(qn("w:keepNext")) is not None for p in row._tr.iter(qn("w:p")))
        for row in document.tables[0].rows
    ]
    texts = [row.cells[0].text for row in document.tables[0].rows]
    # Also the empty rows between them. Else Word prints the title on both pages.
    first = texts.index("Age")
    assert kept[:first] == [True] * first
    assert not kept[first]


def test_a_figure_brings_its_picture_and_takes_only_its_own_room():
    plot, axes = plt.subplots(figsize=(6, 3))
    axes.plot([1, 2])
    document = article("[Figure 1]", "[Figure 2]")
    for number in (1, 2):
        made = tr.figure(plot)
        made.title(f"Figure {number}").to_docx(document, at=f"[Figure {number}]")
    plt.close(plot)
    again = reopened(document)
    assert len(again.inline_shapes) == 2
    ids = [shape._inline.docPr.id for shape in again.inline_shapes]
    assert len(set(ids)) == 2
    for table, shape in zip(again.tables, again.inline_shapes, strict=True):
        assert table.rows[-1].height == pytest.approx(shape.height, abs=700)
        assert shape.width / shape.height == pytest.approx(2, abs=0.01)
    file = io.BytesIO()
    document.save(file)
    names = zipfile.ZipFile(file).namelist()
    assert sum(name.startswith("word/media/") for name in names) == 1  # The same plot.


def test_saving_the_report_is_not_changed():
    one = report()
    before = one.frame
    one.to_docx(article("[Table 1]"), at="[Table 1]")
    assert one.frame.equals(before)
    assert one._says == report()._says
