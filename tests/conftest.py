import io
from dataclasses import replace

import matplotlib.pyplot as plt
import pytest
from reportlab.pdfbase import pdfmetrics

from tabreport import Report, _align, _marks, _resolve, _table
from tabreport._formats import docx, pdf_fonts, rtf
from tabreport._model import Piece, Table


@pytest.fixture
def made():
    """A report as bytes: ``made(report, "pdf")``."""

    def make(report, kind):
        out = io.BytesIO()
        report.save(out, format=kind)
        return out.getvalue()

    return make


@pytest.fixture
def no_faces(monkeypatch):
    """No font is read yet, and ReportLab forgets the fonts of this test."""
    before = dict(pdfmetrics._fonts)
    monkeypatch.setattr(pdf_fonts, "_FACES", {})
    yield
    pdfmetrics._fonts.update(before)


@pytest.fixture
def plot():
    figure, axes = plt.subplots(figsize=(4, 2))
    axes.plot([1, 3, 2])
    yield figure
    plt.close(figure)


@pytest.fixture
def size_as_in_r(monkeypatch):
    """In R the usual text has 10 points and one font, in files and on a screen."""
    worked_out = Report._worked_out

    def ten(one):
        page = replace(one.says.page, screen_font=None)
        return replace(one, says=replace(one.says, page=page.on_screen))

    monkeypatch.setattr(
        Report, "_worked_out", lambda self: [ten(one) for one in worked_out(self)]
    )


@pytest.fixture
def lines_as_in_r(monkeypatch):
    """R draws the line below a label over several columns up to the next one.

    Its notes begin at the margin of the page, and not below the edge of the table. Its
    titles are as wide as the table. Two empty lines stand between a title and the label
    of a page. Word ends all pages, and repeats no label on them.
    """
    monkeypatch.setattr(Table, "label_above", 1)
    monkeypatch.setattr(Table, "notes_start", 0)
    monkeypatch.setattr(
        Table,
        "title_room",
        lambda self, look: (self.start, self.start + self.edges[-1]),
    )
    for writer in (docx, rtf):
        monkeypatch.setattr(writer, "under", lambda row, cell: (None, 0, cell))
        monkeypatch.setattr(writer, "pages_of", lambda table, *_: [table])


@pytest.fixture
def blocks_as_in_r(monkeypatch):
    """In R only ``keep_together=`` keeps rows on one page."""
    blocks = _table._blocks
    monkeypatch.setattr(
        _table,
        "_blocks",
        lambda draft, leaves: blocks(draft, leaves) if draft.together else None,
    )


@pytest.fixture
def layout_as_in_r(monkeypatch, blocks_as_in_r):
    """R lines the brackets up in each group alone, so they move between groups.

    It breaks a label into its words where the numbers below it are narrow, and the
    mark before a note is not raised.
    """
    monkeypatch.setattr(_marks, "_start", lambda mark: (Piece(mark), Piece(" ")))
    monkeypatch.setattr(_align, "_share", lambda shapes, kinds: None)
    monkeypatch.setattr(_align, "_loosen", lambda splits, kinds, shapes: None)
    monkeypatch.setattr(_resolve, "_label_lines", lambda column, page: 0.0)
    monkeypatch.setattr(
        _resolve, "_fewer_lines", lambda columns, fixed, widths, room, page: widths
    )
