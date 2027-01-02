"""RTF, Word and Markdown files are the same as those of the R package.

In the files of R, tools/half_up.py has rounded a half up, as SAS does. The only
differences allowed here are the name of the program that made the file, one empty line
in place of two between a title and the label of a page, no "(continued)" behind the
title of the second panel of a wide table, the names of panels in Markdown, where each
page value has a table of its own, the gap between the lines below two labels, the line
at the end of each page of a long table, and what `same.open_ended` names, such as the
place of the page footer (test_pages.py checks ours). R can divide a block that is
longer than a page after some rows, so the marks that keep rows together are not
compared there.
"""

import re
from pathlib import Path

import pandas as pd
import polars as pl
import pytest
from readers import docx_parts
from same import open_ended, table_for_each_page
from tables import TABLES, sales, styled

HERE = Path(__file__).parent / "reference"


# The same look, written in another way.
SAME_IN_RTF = [
    (r"{\i {\b both}} {\f1 code}", r"{\b \i both} code"),
]


@pytest.mark.parametrize("name", TABLES)
def test_rtf_is_the_same_as_r(name, made, lines_as_in_r, size_as_in_r, blocks_as_in_r):
    ours = made(TABLES[name](), "rtf").decode("ascii")
    theirs = (HERE / f"{name}.rtf").read_text()
    for r, python in SAME_IN_RTF:
        assert (r in theirs) == (name == "marked")
        theirs = theirs.replace(r, python)
    if name == "wide":
        assert theirs.count("Table 14.1.1 (continued)}") == 1
        theirs = theirs.replace("Table 14.1.1 (continued)}", "Table 14.1.1}")
    if name == "ae":
        ours, theirs = (text.replace("\\keepn", "") for text in (ours, theirs))
    assert open_ended(ours).splitlines() == open_ended(theirs).splitlines()


@pytest.mark.parametrize("name", TABLES)
def test_word_is_the_same_as_r(name, made, lines_as_in_r, size_as_in_r, blocks_as_in_r):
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
        if name == "ae":
            text = text.replace("<w:keepNext/>", "")
            ours[part] = ours[part].replace("<w:keepNext/>", "")
        assert open_ended(ours[part]).rstrip("\n") == open_ended(text).rstrip("\n"), (
            part
        )


@pytest.mark.parametrize("name", TABLES)
def test_markdown_is_the_same_as_r(name, made):
    file = HERE / f"{name}.md"
    theirs = re.sub(r"\*Panel \d\*<br/>", "", file.read_text("utf-8"))
    theirs = table_for_each_page(theirs)
    assert made(TABLES[name](), "md").decode("utf-8") == theirs


@pytest.mark.parametrize("table", [sales, styled])
@pytest.mark.parametrize("kind", ["rtf", "docx"])
def test_pandas_and_polars_give_the_same_file(table, kind, made):
    assert made(table(pd.DataFrame), kind) == made(table(pl.DataFrame), kind)
