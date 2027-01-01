"""The mark at the title of each table, from which Word makes a list of tables."""

import re
import xml.etree.ElementTree as ET

import pandas as pd
import pytest
from great_tables import GT
from readers import docx_parts

import tabreport as tr

AGE = pd.DataFrame({"stat": ["n", "Mean"], "drug": ["90", "63.3"]})
SEX = pd.DataFrame({"sex": ["F", "M"], "stat": ["n", "n"], "drug": ["53", "37"]})
RUN = (
    '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText '
    'xml:space="preserve"> TC "{}" \\f {} \\l 1 </w:instrText></w:r>'
    '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
)


def in_word(raw):
    """Each mark in the text of a Word file: its list, and its words."""
    parts = docx_parts(raw)
    assert not any("instrText" in xml for name, xml in parts.items() if name != TEXT)
    ET.fromstring(parts[TEXT])
    found = re.findall(r'> TC "(.*?)(?<!\\)" \\f (\w) \\l 1 <', parts[TEXT])
    return [(kind, words) for words, kind in found]


TEXT = "word/document.xml"


def in_rtf(raw):
    text = raw.decode("ascii")
    assert text.count("{") - text.count("\\{") == text.count("}") - text.count("\\}")
    found = re.findall(r"\{\\tc\\tcf(\d+)\\tcl1\{\\v (.*?)\}\}", text)
    return [(chr(int(kind)), words) for kind, words in found]


def age(*titles):
    return tr.Report(AGE, row_labels="stat").title(*titles)


def test_each_table_and_figure_has_one_mark(made, plot):
    report = tr.Report(
        [
            age("Table 1", "Age", "", "Safety population"),
            tr.Report(AGE),
            tr.Report(plot).title("Figure 1", "Response"),
            tr.Report(GT(AGE).tab_header("Table 2", "Of great_tables")),
        ]
    )
    want = [
        ("T", "Table 1, Age, Safety population"),
        ("F", "Figure 1, Response"),
        ("T", "Table 2, Of great_tables"),
    ]
    assert in_word(made(report, "docx")) == want
    assert in_rtf(made(report, "rtf")) == want


def test_the_mark_stands_in_front_of_the_first_title(made):
    report = age("Table 1", "Age")
    xml = docx_parts(made(report, "docx"))[TEXT]
    mark = RUN.format("Table 1, Age", "T")
    assert mark in xml
    assert re.match(r'<w:r>(?!.*</w:p>.*Table 1<).*?<w:t xml:space="preserve">Table 1<',
                    xml.split(mark)[1])  # fmt: skip
    assert r"{\b {\tc\tcf84\tcl1{\v Table 1, Age}}Table 1}\cell" in made(
        report, "rtf"
    ).decode("ascii")


def test_the_pages_of_one_table_are_one_entry(made):
    pages = tr.Report(SEX, row_labels="stat", pages="sex").title("Table 1")
    wide = pd.DataFrame({f"column {i}": ["a long text " * 2] for i in range(30)})
    for report in (pages, tr.Report(wide).title("Table 1")):
        assert in_word(made(report, "docx")) == [("T", "Table 1")]
        assert in_rtf(made(report, "rtf")) == [("T", "Table 1")]
    named = pages.title("Table 1", "Sex: {sex}")
    want = [("T", "Table 1, Sex: F"), ("T", "Table 1, Sex: M")]
    assert in_word(made(named, "docx")) == in_rtf(made(named, "rtf")) == want


def test_the_pages_of_a_long_listing_are_one_entry(made):
    """The pages are tables that live only for a moment, so an ``id`` comes again."""
    for start in range(12):
        parts = [
            pd.DataFrame({"arm": str(k), "id": [i // (2 + k % 7) for i in range(rows)]})
            for k, rows in enumerate(range(60 + start, 300, 45))
        ]
        data = pd.concat(parts).assign(term="a")
        report = tr.Report(data, pages="arm", sections="id").title("Listing 1")
        report = report.section_labels(own_column=True).blank_lines(visible=False)
        assert in_word(made(report, "docx")) == [("T", "Listing 1")]
        assert in_rtf(made(report, "rtf")) == [("T", "Listing 1")]


def test_two_tables_with_the_same_title_are_two_entries(made):
    sexes = tr.Report(SEX, row_labels="stat", pages="sex").title("Table 1")
    wide = pd.DataFrame({f"column {i}": ["a long text " * 2] for i in range(30)})
    many = [age("Table 1"), sexes, tr.Report(wide).title("Table 1"), age("Table 1")]
    parts = tr.one_page([age("Table 1"), age("Table 1")])
    for report, number in ((tr.Report(many), 4), (parts, 2)):
        want = [("T", "Table 1")] * number
        assert in_word(made(report, "docx")) == in_rtf(made(report, "rtf")) == want


def test_a_page_with_parts_has_its_own_title_or_those_of_its_parts(made, plot):
    parts = [tr.Report(plot).title("Figure 1"), age("Table 1")]
    page = tr.one_page(parts)
    want = [("F", "Figure 1"), ("T", "Table 1")]
    assert in_word(made(page, "docx")) == in_rtf(made(page, "rtf")) == want
    titled = page.title("Figure 2")
    assert in_word(made(titled, "docx")) == [("F", "Figure 2")]
    assert in_rtf(made(titled, "rtf")) == [("F", "Figure 2")]


def test_signs_in_a_title(made):
    report = age('5 "mg" \\ <b> & ä {{x}}', tr.markdown("**AUC~0-24~**"))
    word = [("T", r"5 \"mg\" \\ &lt;b&gt; &amp; ä {x}, AUC0-24")]
    assert in_word(made(report, "docx")) == word
    rtf = made(report, "rtf").decode("ascii")
    assert r'{\v 5 "mg" \\ <b> & \u228? \{x\}, AUC0-24}' in rtf


def test_other_files_have_no_mark(made):
    for kind in ("html", "md", "xlsx"):
        assert b"TC " not in made(age("Table 1"), kind)
    pytest.importorskip("great_tables")
    assert "instrText" not in age("Table 1").to_gt().as_raw_html()
