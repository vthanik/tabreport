"""A footnote whose second line starts under its text: ``hanging=True``."""

from __future__ import annotations

import io
import re
import zipfile
from typing import Any

import pandas as pd
import pdfplumber
import pytest

import tabreport as tr

LONG = "Subjects with several events are counted once in each class and term. " * 4
DATA = pd.DataFrame({"Term": ["Headache"], "Drug": ["12 (14.0)"]})


def made(report: Any, kind: str) -> bytes:
    out = io.BytesIO()
    report.save(out, format=kind)
    return out.getvalue()


def starts(report: Any, word: str = "") -> list[float]:
    """Where each line below the table starts in the PDF, in points."""
    page = pdfplumber.open(io.BytesIO(made(report, "pdf"))).pages[0]
    lines: dict[int, float] = {}
    for one in page.extract_words():
        if one["top"] > page.search("Headache")[0]["bottom"] + 1:
            # A raised mark belongs to the line that it stands in.
            row = next((y for y in lines if abs(y - one["bottom"]) < 6), one["bottom"])
            lines[row] = min(one["x0"], lines.get(row, 1e9))
    return list(lines.values())


def second_word(report: Any) -> float:
    page = pdfplumber.open(io.BytesIO(made(report, "pdf"))).pages[0]
    return min(one["x0"] for one in page.extract_words() if one["text"] == "Subjects")


@pytest.mark.parametrize("font", ["Courier New", "Arial"])
@pytest.mark.parametrize("place", ["page", "table"])
@pytest.mark.parametrize("first", ["[1]", "Note:", None])
def test_the_second_line_starts_under_the_text(
    font: str, place: Any, first: str | None
) -> None:
    report = tr.Report(DATA).page(font=font, footnote_place=place, full_width=True)
    if first:
        report = report.footnote(f"{first} {LONG}")
    else:
        report = report.footnote(LONG, columns="Drug")
    plain = starts(report)
    assert max(plain) - min(plain) < 1
    hung = report.style(part="footnote", hanging=True)
    left, *others = starts(hung)
    assert left == pytest.approx(plain[0], abs=0.1)
    assert others and all(
        x == pytest.approx(second_word(hung), abs=0.6) for x in others
    )


def test_word_and_rtf_have_a_hanging_indent() -> None:
    report = tr.Report(DATA).footnote(f"[1] {LONG}")
    hung = report.style(part="footnote", hanging=True)
    # Four letters of Courier New with 9 points: 21.6 points.
    files = zipfile.ZipFile(io.BytesIO(made(hung, "docx")))
    foot = "".join(files.read(n).decode() for n in files.namelist() if "footer" in n)
    assert '<w:ind w:left="432" w:hanging="432"/>' in foot
    assert r"\li432\fi-432" in made(hung, "rtf").decode()
    assert "text-indent:-" in made(hung, "html").decode()
    for kind in ("rtf", "html"):
        assert not re.search(r"\\fi-|text-indent", made(report, kind).decode())


def test_only_the_chosen_line_hangs() -> None:
    report = tr.Report(DATA).footnote(f"[1] {LONG}", f"[2] {LONG}")
    text = made(report.style(part="footnote", rows=2, hanging=True), "rtf").decode()
    assert text.count(r"\fi-") == 1


def test_a_centered_or_single_word_note_does_not_hang() -> None:
    word = tr.Report(DATA).footnote("Draft").style(part="footnote", hanging=True)
    middle = tr.Report(DATA).footnote(f"[1] {LONG}")
    middle = middle.style(part="footnote", hanging=True, align="center")
    for report in (word, middle):
        assert r"\fi-" not in made(report, "rtf").decode()


ADDRESS = "https://www.example.org/a/very/long/address/of/a/page/table-14"


@pytest.mark.parametrize("place", ["page", "table"])
@pytest.mark.parametrize("first", [ADDRESS, "Abbreviations_of_this_table:"])
def test_a_long_first_word_is_no_mark(place: Any, first: str) -> None:
    if place == "page" and first != ADDRESS:
        first = 2 * first  # there is more room than below the small table
    report = tr.Report(DATA).footnote(f"{first} {LONG}").page(footnote_place=place)
    hung = report.style(part="footnote", hanging=True)
    assert starts(hung) == starts(report)
    for kind in ("docx", "rtf", "html"):
        whole = made(hung, kind)
        if kind == "docx":
            files = zipfile.ZipFile(io.BytesIO(whole))
            whole = b"".join(files.read(n) for n in files.namelist())
        assert not re.search(rb"w:hanging|\\fi-|text-indent:-", whole)


def test_a_long_first_word_leaves_the_other_notes_alone() -> None:
    report = tr.Report(DATA).footnote(f"[1] {LONG}", f"{ADDRESS} {LONG}")
    text = made(report.style(part="footnote", hanging=True), "rtf").decode()
    assert text.count(r"\fi-") == 1


def test_hanging_is_only_for_footnotes() -> None:
    with pytest.raises(tr.ReportError, match="hanging= cannot be used with a title"):
        tr.Report(DATA).title("x").style(part="title", hanging=True)
    with pytest.raises(tr.ReportError, match="hanging= must be True or False"):
        tr.Report(DATA).footnote("x").style(part="footnote", hanging=3)  # type: ignore[arg-type]
