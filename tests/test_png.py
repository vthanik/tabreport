"""A table as a picture: ``.save("table-1.png")``."""

from __future__ import annotations

import io
import sys
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from PIL import Image

import tabreport as tr

DATA = pd.DataFrame({"Name": ["Age", "Weight"], "Drug": ["61.3 (9.1)", "70.2 (8.8)"]})


def picture(report: Any) -> Image.Image:
    out = io.BytesIO()
    report.save(out, format="png")
    return Image.open(out)


def ink(image: Image.Image) -> tuple[int, int, int, int]:
    """Left, top, right, bottom of what is not white."""
    dark = np.asarray(image.convert("L")) < 200
    down, across = np.flatnonzero(dark.any(1)), np.flatnonzero(dark.any(0))
    return across[0], down[0], across[-1] + 1, down[-1] + 1


def test_a_picture_ends_where_the_table_ends(tmp_path: Path) -> None:
    report = (
        tr.Report(DATA).title("Table 1", "Baseline").add_footnote("SD in brackets.")
    )
    report.save(tmp_path / "t.png")
    image = Image.open(tmp_path / "t.png")
    left, top, right, bottom = ink(image)
    assert image.info["dpi"][0] == pytest.approx(300, abs=1)
    for edge in (left, top, image.width - right, image.height - bottom):
        assert 15 <= edge <= 45  # a tenth of an inch
    assert image.height < 2 * 300


def test_the_page_header_and_footer_are_not_in_the_picture() -> None:
    plain = tr.Report(DATA).title("Table 1")
    paged = plain.page_header(left="Study 1").page_footer(right="Page {page}")
    assert picture(plain).tobytes() == picture(paged).tobytes()


def test_the_footnote_stands_below_the_table_in_the_picture() -> None:
    with_note = picture(tr.Report(DATA).add_footnote("One note."))
    assert with_note.height - picture(tr.Report(DATA)).height < 100


def test_a_long_table_is_one_picture() -> None:
    rows = 300
    data = pd.DataFrame({"Row": range(rows), "Value": range(rows)})
    image = picture(tr.Report(data))
    assert image.height > rows * 9 / 72 * 300
    assert image.height > picture(tr.Report(data[:150])).height * 1.9


def two_pages(report: tr.Report, names: list[str]) -> tr.Report:
    half = len(names) // 2
    groups = [names[:half], names[half:]]
    return report.page_breaks(column_groups=groups, repeat_columns=[])


def test_the_columns_of_the_next_page_stand_below() -> None:
    data = pd.DataFrame({f"Column {i}": ["1"] for i in range(6)})
    report = tr.Report(data)
    whole, two = picture(report), picture(two_pages(report, list(data)))
    assert two.width < whole.width and two.height > 1.5 * whole.height


def test_a_wide_table_is_not_cut_at_the_edge_of_the_paper(
    recwarn: pytest.WarningsRecorder,
) -> None:
    def columns(count: int, half: bool = False) -> Image.Image:
        names = [f"A rather long heading {i:02}" for i in range(count)]
        report = tr.Report(pd.DataFrame({name: ["1234567 (12.3)"] for name in names}))
        report = report.cells(align="decimal")
        return picture(two_pages(report, names) if half else report)

    one, wide = columns(1), columns(25)
    frame = 60  # the white edges
    assert wide.width - frame == pytest.approx(25 * (one.width - frame), rel=0.05)
    left, _, right, _ = ink(wide)
    assert 15 <= left <= 45 and 15 <= wide.width - right <= 45
    assert 0.5 < columns(25, half=True).width / wide.width < 0.6
    assert not recwarn.list  # a picture has no paper that it could be too wide for


def test_widths_in_percent_can_be_wider_than_the_paper() -> None:
    data = pd.DataFrame({name: ["1"] for name in "abc"})
    image = picture(tr.Report(data).cells(columns=list("abc"), width="40%"))
    assert image.width == pytest.approx(1.2 * 9 * 300 + 60, abs=20)


def test_a_picture_that_is_too_wide_says_so() -> None:
    data = pd.DataFrame({f"Column number {i}": ["1234567 (12.3)"] for i in range(200)})
    with pytest.raises(tr.ReportError, match=r"too wide for a picture.*columns"):
        picture(tr.Report(data))


def test_a_plot_and_several_reports() -> None:
    drawn, axes = plt.subplots(figsize=(4, 2))
    axes.plot([1, 2])
    alone = picture(tr.Report(drawn).title("Figure 1"))
    assert 3 * 300 < alone.width < 10 * 300
    both = picture(tr.Report([DATA, DATA]))
    assert both.height > 1.8 * picture(tr.Report(DATA)).height


def test_a_picture_that_is_too_long_says_so(tmp_path: Path) -> None:
    data = pd.DataFrame({"Row": range(3000)})
    with pytest.raises(tr.ReportError, match=r"too long for a picture.*\.pdf"):
        tr.Report(data).save(tmp_path / "t.png")
    assert not list(tmp_path.iterdir())


def test_without_the_package_the_error_says_what_to_install(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "pypdfium2", None)
    with pytest.raises(tr.ReportError, match="pip install pypdfium2"):
        picture(tr.Report(DATA))
