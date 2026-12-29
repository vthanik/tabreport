"""The table as text, for a terminal: ``repr()`` and ``print()``."""

import pandas as pd
import pytest
from great_tables import GT

import tabular_report as tr

SEX = pd.DataFrame(
    {
        "what": ["Age", "Age", "Sex"],
        "row": ["Mean (SD)", "Min, Max", "Women"],
        "a": ["75.2 (8.59)", "52, 89", "53 (61.6)"],
        "b": ["6.0 (8.1)", "51, 88", "5 (7.3)"],
        "seq": [1, 2, 3],
    }
)


def test_a_report_prints_its_table() -> None:
    report = (
        tr.Report(SEX, columns={"row": "", "a": "Placebo", "b": "Drug"})
        .title("Table 1")
        .show_n({"a": 86, "b": 9})
        .groups("what")
        .spanners({"Both": ["a", "b"]})
        .footnote("SD: standard deviation.")
    )
    assert repr(report) == str(report)
    assert str(report) == "\n".join(
        [
            "              Table 1",
            "────────────────────────────────────",
            "                      Both",
            "             ───────────────────────",
            "               Placebo       Drug",
            "                N=86         N=9",
            "────────────────────────────────────",
            "Age",
            "  Mean (SD)  75.2 (8.59)   6.0 (8.1)",
            "  Min, Max   52,   89     51,   88",
            "",
            "Sex",
            "  Women      53 (61.6)     5 (7.3)",
            "────────────────────────────────────",
            "SD: standard deviation.",
            "Columns not shown: seq",
        ]
    )


def test_the_font_of_the_page_does_not_move_the_numbers() -> None:
    report = tr.Report(SEX)
    assert str(report.page(font="Times New Roman")) == str(report)


def test_a_long_table_shows_its_first_rows_and_says_so() -> None:
    long = tr.Report(pd.DataFrame({"n": [f"row {i}" for i in range(200)]}))
    text = str(long)
    assert "row 24" in text and "row 25" not in text
    assert '… and 175 more rows. .view(rows="all") shows all of them.' in text
    assert "row 199" in str(long.view(rows="all"))
    assert "more rows" not in str(long.view(rows="all"))
    some = str(long.view(rows=3))
    assert "row 2" in some and "row 3" not in some and "197 more" in some


def test_each_section_stands_below_its_name() -> None:
    text = str(tr.Report(SEX).split_by("what").title("One title").footnote("One note"))
    assert text.count("One title") == text.count("One note") == 1
    assert text.index("what: Age") < text.index("Min, Max") < text.index("what: Sex")


def test_a_long_text_goes_on_in_the_next_line() -> None:
    text = str(tr.Report(pd.DataFrame({"t": ["word " * 20], "n": ["1"]})))
    assert max(map(len, text.splitlines())) <= 43
    assert text.count("word") == 20


def test_a_table_of_great_tables_prints_too() -> None:
    table = GT(SEX[["row", "a"]]).tab_header("Two groups").tab_source_note("A source")
    lines = str(tr.Report(table)).splitlines()
    assert lines[0].strip() == "Two groups"
    assert lines[-1] == "A source" and set(lines[-2]) == {"─"}
    assert "75.2 (8.59)" in "\n".join(lines)


@pytest.mark.parametrize("rows", [0, 1])
def test_a_table_without_rows_or_with_one(rows: int) -> None:
    text = str(tr.Report(SEX.head(rows)))
    assert ("No data available to report" in text) == (rows == 0)
