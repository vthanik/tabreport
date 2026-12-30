"""RTF, Word and Markdown files are the same as those of the R package.

In the files of R, tools/half_up.py has rounded a half up, as SAS does. The only
differences allowed here are the name of the program that made the file,
"(continued)" on the second panel of a wide table in Word, the names of panels in
Markdown, which has no pages, the gap between the lines below two headings, and the
line at the end of each page of a long table.
"""

import re
from pathlib import Path

import pandas as pd
import polars as pl
import pytest
from readers import docx_parts
from same import open_ended
from tables import TABLES, sales, styled

HERE = Path(__file__).parent / "reference"


# The same look, written in another way.
SAME_IN_RTF = [
    (r"{\i {\b both}} {\f1 code}", r"{\b \i both} code"),
]


@pytest.mark.parametrize("name", TABLES)
def test_rtf_is_the_same_as_r(name, made, lines_as_in_r, size_as_in_r):
    ours = made(TABLES[name](), "rtf").decode("ascii")
    theirs = (HERE / f"{name}.rtf").read_text()
    for r, python in SAME_IN_RTF:
        assert (r in theirs) == (name == "marked")
        theirs = theirs.replace(r, python)
    assert open_ended(ours).splitlines() == open_ended(theirs).splitlines()


@pytest.mark.parametrize("name", TABLES)
def test_word_is_the_same_as_r(name, made, lines_as_in_r, size_as_in_r):
    ours = docx_parts(made(TABLES[name](), "docx"))
    folder = HERE / f"{name}_docx"
    theirs = {
        str(p.relative_to(folder)): p.read_text("utf-8")
        for p in folder.rglob("*")
        if p.is_file()
    }
    assert sorted(ours) == sorted(theirs)
    for part, text in theirs.items():
        text = text.replace("tabular (R package)", "tabreport (Python)")
        text = text.replace("<dc:creator>tabular<", "<dc:creator>tabreport<")
        if name == "wide" and part == "word/document.xml":
            # R says "(continued)" on the second panel in RTF, but not in Word.
            assert text.count(">Table 14.1.1<") == 2
            first, second = text.split("</w:tbl>", 1)
            second = second.replace(">Table 14.1.1<", ">Table 14.1.1 (continued)<")
            text = f"{first}</w:tbl>{second}"
        assert open_ended(ours[part]).rstrip("\n") == text.rstrip("\n"), part


@pytest.mark.parametrize("name", TABLES)
def test_markdown_is_the_same_as_r(name, made):
    file = HERE / f"{name}.md"
    theirs = re.sub(r"\*Panel \d\*<br/>", "", file.read_text("utf-8"))
    assert made(TABLES[name](), "md").decode("utf-8") == theirs


@pytest.mark.parametrize("table", [sales, styled])
@pytest.mark.parametrize("kind", ["rtf", "docx"])
def test_pandas_and_polars_give_the_same_file(table, kind, made):
    assert made(table(pd.DataFrame), kind) == made(table(pl.DataFrame), kind)
