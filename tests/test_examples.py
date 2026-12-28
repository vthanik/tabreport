"""The tables of the 36 example articles of the R package are the same in Python.

The only differences allowed are "(continued)" on the second panel in Word, and two
colours that R loses.
"""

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
def test_rtf_is_the_same_as_r(folder, made):
    ours = made(ALL[folder](), "rtf").decode("ascii")
    theirs = (folder / "table.rtf").read_text("ascii")
    ours, theirs = same.rtf(ours), same.rtf(theirs)
    if folder.name == "parts":
        # R loses the colour of the line under a title.
        red = "\\brdrcf<\\red255\\green0\\blue0>"
        assert red not in "".join(theirs)
        ours = [line.replace(red, "") for line in ours]
    assert ours == theirs


@each
def test_word_is_the_same_as_r(folder, made):
    parts = docx_parts(made(ALL[folder](), "docx"))
    edges = ("word/document", "word/header", "word/footer")
    ours = {part[5:]: text for part, text in parts.items() if part.startswith(edges)}
    theirs = {file.name: file.read_text("utf-8") for file in folder.glob("*.xml")}
    assert sorted(ours) == sorted(theirs)
    if folder.name == "wide-table":
        assert ours["document.xml"].count(" (continued)<") == 1
        ours["document.xml"] = ours["document.xml"].replace(" (continued)<", "<")
    if folder.name == "parts":
        # R loses the colour of the text in a page header.
        grey = '<w:rPr><w:color w:val="808080"/></w:rPr>'
        counts = [part["header1.xml"].count(grey) for part in (ours, theirs)]
        assert counts == [4, 2]
        for part in (ours, theirs):
            part["header1.xml"] = part["header1.xml"].replace(grey, "")
    for part, text in theirs.items():
        assert same.word(ours[part]) == same.word(text), part


def test_every_example_is_here():
    folders = {path.name for path in OF_EXAMPLES.iterdir() if path.is_dir()}
    assert folders == set(EXAMPLES)
    assert len(folders) == 36
