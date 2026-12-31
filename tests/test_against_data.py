"""Every file, read back by other programs, holds the data: no R involved."""

import pandas as pd
import pytest
from readers import docx_rows, pdf_lines, plain, rtf_rows
from tables import ARMS, SALES, SEXES, ae, by_sex, demo, pressure, sales, wide

import tabreport as tr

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


def _file_rows(kind, raw):
    """Rows of any file as joined text, without titles, headers and notes."""
    if kind == "pdf":
        rows = [line for page in pdf_lines(raw) for line in page]
    else:
        # python-docx gives a merged cell once for each column.
        rows = [
            "".join(dict.fromkeys(r)) if len(set(r)) == 1 else "".join(r)
            for r in READ[kind](raw)
        ]
    return [t for t in map(plain, rows) if t]


@pytest.mark.parametrize("kind", ["rtf", "docx", "pdf"])
def test_adverse_events(kind, made):
    data = tr.data.adverse_events()
    want = [
        plain(term + "".join(cells))
        for term, *cells in zip(data["term"], *(data[a] for a in ARMS), strict=True)
    ]
    rows = _file_rows(kind, made(ae(), kind))
    first = rows.index(want[0])
    if kind == "pdf":
        # Everything that is printed again on each page.
        again = {*rows[:first], "Asubjectiscountedonceineachrow."}
        rows = [r for r in rows if r not in again]
        first = 0
    assert rows[first:] == want


@pytest.mark.parametrize("kind", ["rtf", "docx", "pdf"])
def test_groups_of_columns(kind, made):
    data = tr.data.demographics()
    rows = _file_rows(kind, made(wide(), kind))
    for arms in (["placebo", "drug_50"], ["drug_100", "Total"]):
        header = plain("Statistic" + "".join(ARMS[a] for a in arms))
        want, last = [header], None
        for _, row in data.iterrows():
            if row["variable"] != last:
                last = row["variable"]
                want.append(plain(last))
            want.append(plain(row["stat_label"] + "".join(row[a] for a in arms)))
        first = rows.index(header)
        assert rows[first : first + len(want)] == want


@pytest.mark.parametrize("kind", ["rtf", "docx", "pdf"])
def test_pages(kind, made):
    data = pressure()
    rows = _file_rows(kind, made(by_sex(), kind))
    text = "\n".join(rows)
    first, second = text.split("Sex:F")[1].split("Sex:M")
    for sex, part in (("F", first), ("M", second)):
        for (one, _), n in SEXES.items():
            assert one != sex or f"N={n}" in part
        want = []
        for visit in ("Baseline", "Week 8"):
            want.append(plain(visit))
            for _, row in data[(data.sex == sex) & (data.visit == visit)].iterrows():
                want.append(plain(row["stat_label"] + "".join(row[a] for a in ARMS)))
        lines = part.split("\n")
        start = lines.index("Baseline")
        assert lines[start : start + len(want)] == want


@pytest.mark.parametrize("kind", ["rtf", "docx", "pdf"])
def test_words_that_look_like_commands(kind, made):
    words = ["{a}", "\\par", "<w:p/>", "&amp;", "a&b", "%s", "**x**", "{name}"]
    raw = made(tr.Report(pd.DataFrame({"x": words})), kind)
    if kind == "pdf":
        got = [plain(line) for line in pdf_lines(raw)[0]]
    else:
        got = [plain(row[0]) for row in READ[kind](raw)]
    assert got == ["x", *words]
