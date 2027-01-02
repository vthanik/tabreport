"""``{table_page}`` and ``{table_pages}``: the pages of one table in a long file."""

import re
import xml.etree.ElementTree as ET

import pandas as pd
import pytest
from readers import docx_parts, pdf_lines
from seen import Told

import tabreport as tr
from tabreport import _report

OWN = "{table_page} of {table_pages}, {page} of {pages}"


def long(rows, name="Long", **words):
    data = pd.DataFrame({"row": [f"{name} {i}" for i in range(rows)], "x": "1"})
    data["part"] = ["A" if i < rows / 2 else "B" for i in range(rows)]
    return tr.Report(data, row_labels="row", **words, columns=["x"]).column_headers(
        {"x": "x"}
    )


def file_of(*reports, **words):
    return tr.Report([*reports]).page_header(right=OWN, **words)


def top(raw):
    return [page[0] for page in pdf_lines(raw)]


def test_each_table_has_its_own_numbers_in_a_pdf(made):
    first = long(70)
    alone = len(top(made(first.page_header(right="x"), "pdf")))
    assert alone > 1
    both = alone + 1
    want = [f"{i} of {alone}, {i} of {both}" for i in range(1, both)]
    want.append(f"1 of 1, {both} of {both}")
    assert top(made(file_of(first, long(3)), "pdf")) == want


def test_all_pages_of_a_table_count_together(made):
    parts = long(6, pages="part")
    want = ["1 of 2, 1 of 3", "2 of 2, 2 of 3", "1 of 1, 3 of 3"]
    assert top(made(file_of(parts, long(3)), "pdf")) == want
    object_ = Told([long(3), long(3)])
    assert top(made(file_of(object_, long(3)), "pdf")) == want
    wide = pd.DataFrame({f"column {i}": ["12345678"] for i in range(16)})
    found = top(made(file_of(long(3), wide), "pdf"))
    last = len(found) - 1
    assert last > 1 and found[-1].startswith(f"{last} of {last}, ")


def test_a_file_with_one_value_counts_its_own_pages(tmp_path):
    report = long(6, pages="part").page_footer(left="{table_page}/{table_pages}")
    report.save(tmp_path / "{part}.pdf")
    for part in "AB":
        (page,) = pdf_lines((tmp_path / f"{part}.pdf").read_bytes())
        assert page[-1] == "1/1"


# ---- Word and RTF count themselves ---------------------------------------------


def word_codes(xml):
    """The codes of the fields, with a field inside another one in brackets."""
    out = ""
    for tag, kind, code in re.findall(
        r'<w:(fldChar) w:fldCharType="(\w+)"/>|<w:instrText[^>]*>(.*?)</w:instrText>',
        xml,
    ):
        out += {"begin": "{", "end": "}"}.get(kind, "") if tag else code
    return re.sub(r" +", " ", out)


def test_word_counts_the_pages_from_a_bookmark(made):
    parts = docx_parts(made(file_of(long(3), long(6, pages="part")), "docx"))
    for name in parts:
        if name.endswith(".xml"):
            ET.fromstring(parts[name])
    body, heads = parts["word/document.xml"], sorted(n for n in parts if "header" in n)
    assert len(heads) == 2  # Each table names its own bookmark.
    first, second = (word_codes(parts[name]) for name in heads)
    assert first == "{= {PAGE} - {PAGEREF table_1} + 1}"
    assert 'w:instr="SECTIONPAGES ' in parts[heads[0]]
    assert second == (
        "{= {PAGE} - {PAGEREF table_2} + 1}"
        "{= {PAGEREF table_2_end} - {PAGEREF table_2} + 1}"
    )
    names = re.findall(r'<w:bookmarkStart w:id="(\d+)" w:name="(\w+)"/>', body)
    assert [name for _, name in names] == ["table_1", "table_2", "table_2_end"]
    assert re.findall(r'<w:bookmarkEnd w:id="(\d+)"/>', body) == [i for i, _ in names]
    # The first one is in the first row, and the last one behind the last table.
    before, after = body.split('w:name="table_2_end"')
    assert before.count("<w:tbl>") == 3 and "<w:tbl>" not in after


def test_rtf_counts_the_pages_from_a_bookmark(made):
    text = made(file_of(long(3), long(6, pages="part")), "rtf").decode("ascii")
    assert text.count("{") == text.count("}")
    page = r"{\field{\*\fldinst PAGE}}"
    start = r"{\field{\*\fldinst PAGEREF table_2}}"
    end = r"{\field{\*\fldinst PAGEREF table_2_end}}"
    assert text.count(rf"{{\field{{\*\fldinst = {page} - {start} + 1}}}}") == 2
    assert text.count(rf"{{\field{{\*\fldinst = {end} - {start} + 1}}}}") == 2
    assert text.count(r"{\field{\*\fldinst SECTIONPAGES}}") == 1
    marks = re.findall(r"\{\\\*\\bkmkstart (\w+)\}\{\\\*\\bkmkend (\w+)\}", text)
    assert marks == [(n, n) for n in ("table_1", "table_2", "table_2_end")]
    # The last one stands behind the last table of its report, and not the first.
    before, after = text.split(r"{\*\bkmkstart table_2_end}")
    assert "Long 5" in before and "\\row" not in after


def test_a_table_inside_a_quarto_document_has_no_page_header(monkeypatch):
    monkeypatch.setattr(_report, "quarto_target", lambda: "docx")
    text = file_of(long(3))._repr_markdown_()
    assert "Long 2" in text and "PAGE" not in text


@pytest.mark.parametrize("kind", ["docx", "rtf"])
def test_every_number_has_its_bookmark_also_without_a_title(made, kind, plot):
    hidden = long(3).column_headers(visible=False)
    raw = made(file_of(plot, long(3), plot, hidden, long(70)), kind)
    text = "".join(docx_parts(raw).values()) if kind == "docx" else raw.decode("ascii")
    marks = re.findall(r'(?:bkmkstart |w:name=")(table_\w+)', text)
    assert {*re.findall(r"PAGEREF (\w+)", text)} == {*marks}
    assert marks == [f"table_{i}" for i in range(1, 6)]


@pytest.mark.parametrize("kind", ["docx", "rtf"])
def test_no_bookmark_without_need(made, kind):
    raw = made(long(3).page_header(right="{page} of {pages}"), kind)
    text = raw.decode("ascii") if kind == "rtf" else "".join(docx_parts(raw).values())
    assert "bookmark" not in text and "bkmk" not in text


def test_excel_and_markdown(made):
    parts = docx_parts(made(file_of(long(3)), "xlsx"))
    sheet = parts["xl/worksheets/sheet1.xml"]
    assert "&amp;P of &amp;N, &amp;P of &amp;N" in sheet
    assert "1 of 1, 1 of 1" in made(file_of(long(3)), "md").decode()


def test_the_words_are_for_the_edge_of_the_page_only():
    with pytest.raises(tr.ReportError, match=r"'\{table_page\}'"):
        long(3).title("Page {table_page}")
    with pytest.raises(tr.ReportError, match=r"\{table_page\}, \{table_pages\}"):
        long(3).page_header(left="{tablepage}")
