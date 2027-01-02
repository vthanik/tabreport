"""The tables of 36 example articles of the R package are the same in Python.

Besides what `same.open_ended` names, five differences are allowed: one empty line
between a title and the label of a page, no "(continued)" behind the title of the second
panel, no names of panels in Markdown, which has no pages, no gap before a closing
bracket, and a gap between the lines below two labels. The number of an output is not
compared. The files of `lab-shift` were corrected by hand: R rounded 1.25 to 1.2, here
it is 1.3, and N stands on a line of its own. In those of `page-header` the program is
`t_ae.py`.
"""

import re

import pytest
import same
from examples import EXAMPLES
from examples import HERE as OF_EXAMPLES
from extra import EXTRA
from extra import HERE as OF_EXTRA
from readers import docx_parts

ALL = {OF_EXAMPLES / name: make for name, make in EXAMPLES.items()}
ALL |= {OF_EXTRA / name: make for name, make in EXTRA.items()}
each = pytest.mark.parametrize("folder", ALL, ids=lambda folder: folder.name)
pytestmark = pytest.mark.filterwarnings("ignore:.*wider than:UserWarning")


@each
def test_rtf_is_the_same_as_r(
    folder, made, lines_as_in_r, size_as_in_r, layout_as_in_r
):
    ours = made(ALL[folder](), "rtf").decode("ascii")
    theirs = same.brackets((folder / "table.rtf").read_text("ascii"))
    if folder.name == "wide-table":
        assert theirs.count(" (continued)}") == 1
        theirs = theirs.replace(" (continued)}", "}")
    assert same.rtf(same.unnumbered(ours)) == same.rtf(theirs)


@each
def test_word_is_the_same_as_r(
    folder, made, lines_as_in_r, size_as_in_r, layout_as_in_r
):
    parts = docx_parts(made(ALL[folder](), "docx"))
    edges = ("word/document", "word/header", "word/footer")
    ours = {
        part[5:]: same.unnumbered(text)
        for part, text in parts.items()
        if part.startswith(edges)
    }
    theirs = {
        file.name: same.brackets(file.read_text("utf-8"))
        for file in folder.glob("*.xml")
    }
    assert sorted(ours) == sorted(theirs)
    for part, text in theirs.items():
        assert same.word(ours[part]) == same.word(text), part


@each
def test_markdown_is_the_same_as_r(folder, made, layout_as_in_r):
    ours = same.unnumbered(made(ALL[folder](), "md").decode("utf-8"))
    theirs = same.brackets((folder / "table.md").read_text("utf-8"))
    if folder.name == "wide-table":
        assert theirs.count("*Panel 1*<br/>") == 2
        theirs = re.sub(r"\*Panel \d\*<br/>", "", theirs)
    theirs = same.table_for_each_page(theirs)
    # The name of the program and the time.
    stamp = r"(?m)^\S+ \d{2}[A-Z]{3}\d{4} \d\d:\d\d:\d\d"
    assert re.sub(stamp, "", ours) == re.sub(stamp, "", theirs)


def test_every_example_is_here():
    folders = {path.name for path in OF_EXAMPLES.iterdir() if path.is_dir()}
    assert folders == set(EXAMPLES)
    assert len(folders) == 36
