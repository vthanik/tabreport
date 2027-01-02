"""The table as text, for a terminal: ``repr()`` and ``print()``."""

import pandas as pd
import pytest
from great_tables import GT

import tabreport as tr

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
        tr.Report(SEX, row_labels="row", row_groups="what", columns=["a", "b"])
        .title("Table 1")
        .column_headers(
            {"Both": {"a": "Placebo", "b": "Drug"}}, n={"Placebo": 86, "Drug": 9}
        )
        .add_footnote("SD: standard deviation.")
    )
    assert repr(report) == str(report)
    assert str(report) == "\n".join(
        [
            "              Table 1",
            "────────────────────────────────────",
            "                      Both",
            "             ───────────────────────",
            "               Placebo       Drug",
            "               (N=86)       (N=9)",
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
    times = tr.Theme().font("Times New Roman")
    assert str(report.theme(times)) == str(report)


def test_a_long_table_shows_its_first_rows_and_says_so(made) -> None:
    long = tr.Report(pd.DataFrame({"n": [f"row {i}" for i in range(200)]}))
    text = str(long)
    assert "row 24" in text and "row 25" not in text
    assert "… and 175 more rows. A file from .save() holds all of them." in text
    assert "row 199" in made(long, "md").decode()


def test_labels_and_empty_lines_are_no_hidden_rows() -> None:
    data = pd.DataFrame(
        {"visit": [f"Week {i // 2}" for i in range(80)], "n": range(80)}
    )
    text = str(tr.Report(data, row_groups="visit").blank_lines(after="visit"))
    shown = sum(line.strip().isdigit() for line in text.splitlines())
    assert 0 < shown < 25
    assert f"… and {80 - shown} more rows." in text


def test_each_section_stands_below_its_name() -> None:
    text = str(tr.Report(SEX, pages="what").title("Title").add_footnote("Note"))
    assert text.count("Title") == text.count("Note") == 1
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
    assert ("No data" in text) == (rows == 0)


def heads(report) -> list[str]:
    """The lines with the labels."""
    lines = repr(report).splitlines()
    first, second = [i for i, line in enumerate(lines) if line[:1] == "─"][:2]
    return lines[first + 1 : second]


def three_lines(label):
    data = pd.DataFrame({"row": ["Women"], "a": ["1 (50.0)"], "b": ["1 (100)"]})
    report = tr.Report(data, row_labels="row").row_labels(header=label)
    return report.column_headers({"a": "A\nn (%)", "b": "B\nn (%)"}, n={"a": 2, "b": 1})


def test_a_label_stands_beside_the_last_line_of_the_others() -> None:
    assert heads(three_lines("sex")) == [
        "          A         B",
        "        n (%)     n (%)",
        "sex     (N=2)     (N=1)",
    ]
    assert heads(three_lines("class\n  term")) == [
        "           A         B",
        "class    n (%)     n (%)",
        "  term   (N=2)     (N=1)",
    ]


def test_a_label_at_the_top_or_in_the_middle() -> None:
    top = heads(three_lines("sex").column_headers(columns="sex", valign="top"))
    assert [line.startswith("sex") for line in top] == [True, False, False]
    middle = heads(three_lines("sex").column_headers(columns="sex", valign="middle"))
    assert [line.startswith("sex") for line in middle] == [False, True, False]
