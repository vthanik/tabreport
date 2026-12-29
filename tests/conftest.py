import io

import pytest

from tabular_report._formats import docx, rtf


@pytest.fixture
def made():
    """A report as bytes: ``made(report, "pdf")``."""

    def make(report, kind):
        out = io.BytesIO()
        report.save(out, format=kind)
        return out.getvalue()

    return make


@pytest.fixture
def lines_as_in_r(monkeypatch):
    """R draws the line below a heading over several columns up to the next one."""
    for writer in (docx, rtf):
        monkeypatch.setattr(writer, "under", lambda row, cell: (None, 0, cell))
