import io

import pytest


@pytest.fixture
def made():
    """A report as bytes: ``made(report, "pdf")``."""

    def make(report, kind):
        out = io.BytesIO()
        report.save(out, format=kind)
        return out.getvalue()

    return make
