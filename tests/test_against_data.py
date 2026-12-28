"""Every file, read back by other programs, holds the data: no R involved."""

import pandas as pd
import pytest
from readers import docx_rows, pdf_lines, plain, rtf_rows
from tables import ARMS, SALES, demo, sales

import tabular_report as tr

READ = {"rtf": rtf_rows, "docx": docx_rows}


@pytest.mark.parametrize("kind", READ)
def test_sales(kind, made):
    rows = READ[kind](made(sales(), kind))[-5:]
    want = [["Product", "Units", "Revenue"]]
    for product, units, revenue in zip(*SALES.values(), strict=True):
        want.append([product, str(units), f"{revenue:,.2f}"])
    assert [[plain(c) for c in row] for row in rows] == want


def _demo_rows():
    """The rows a reader should see, straight from the data."""
    data = tr.data.demographics()
    out, last = [], None
    for _, row in data.iterrows():
        if row["variable"] != last:
            if last is not None:
                out.append([""] * 5)
            out.append([row["variable"], *[""] * 4])
            last = row["variable"]
        out.append([row["stat_label"], *(row[arm] for arm in ARMS)])
    return [[plain(c) for c in row] for row in out]


def test_demographics_rtf(made):
    rows = [[plain(c) for c in r] for r in rtf_rows(made(demo(), "rtf"))]
    assert rows[6:] == _demo_rows()


def test_demographics_word(made):
    rows = [[plain(c) for c in r] for r in docx_rows(made(demo(), "docx"))]
    want = _demo_rows()
    # python-docx gives the text of a merged cell once for each column.
    want = [[r[0]] * 5 if r[0] and not any(r[1:]) else r for r in want]
    assert rows[6:] == want


def test_demographics_pdf(made):
    (page,) = pdf_lines(made(demo(), "pdf"))
    got = [plain(line) for line in page]
    want = ["".join(r) for r in _demo_rows() if any(r)]
    start = got.index(want[0])
    assert got[start : start + len(want)] == want
    assert got[:3] == ["Table14.1.1", "Demographics", "SafetyPopulation"]
    assert got[-1] == plain(
        "Percentages are based on the number of subjects in each arm."
    )


@pytest.mark.parametrize("kind", ["rtf", "docx", "pdf"])
def test_words_that_look_like_commands(kind, made):
    words = ["{a}", "\\par", "<w:p/>", "&amp;", "a&b", "%s", "**x**", "{name}"]
    raw = made(tr.Report(pd.DataFrame({"x": words})), kind)
    if kind == "pdf":
        got = [plain(line) for line in pdf_lines(raw)[0]]
    else:
        got = [plain(row[0]) for row in READ[kind](raw)]
    assert got == ["x", *words]
