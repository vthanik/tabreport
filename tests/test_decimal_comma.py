"""``.texts(decimal_mark=",")``: our numbers get a comma, texts of the data do not."""

from __future__ import annotations

import io
import re
from typing import Any

import matplotlib.pyplot as plt
import openpyxl
import pandas as pd
import pytest

import tabreport as tr
from tabreport import ReportError

DATA = pd.DataFrame(
    {
        "name": ["10.5% cream", "Gel 2.5", "None"],
        "dose": [1.5, 1234.25, 10.0],
        "count": [3, 1200, 7],
        "said": ["see 4.5", "12.05.2024", "v1.2, 2024"],
    }
)


def comma(given: Any, **words: Any) -> Any:
    return tr.Report(given, **words).formats(decimal_mark=",")


def cells(report: Any, name: str) -> list[str]:
    return [str(v).strip("\u00a0") for v in report.frame[name]]


def book(report: Any) -> Any:
    out = io.BytesIO()
    report.save(out, format="xlsx")
    return openpyxl.load_workbook(io.BytesIO(out.getvalue())).active


def found(sheet: Any, value: Any) -> Any:
    (cell,) = (c for row in sheet.iter_rows() for c in row if c.value == value)
    return cell


class Ages:
    """A table of another package, which knows both marks."""

    def __init__(self, mark: str = ".") -> None:
        self.mark = mark
        self.asked: list[str | None] = []

    def __tabreport__(self, decimal_mark: str | None = None) -> dict[str, Any]:
        self.asked.append(decimal_mark)
        mark = decimal_mark or self.mark
        between = "; " if mark == "," else ", "

        def own(text: str) -> str:
            return text.replace(", ", between).replace(".", mark)

        rows = ["Mean (SD)", own("P2.5, P97.5"), "p"]
        return {
            "data": pd.DataFrame(
                {
                    "label": rows,
                    "drug": [own("63.3 (9.1)"), own("45.1, 80.2"), own("0.0123")],
                    "other": ["10.5% cream", "", ""],
                }
            ),
            "row_labels": "label",
            "numbers": [
                {"drug": {"mean": 63.34, "sd": 9.08}},
                {"drug": {"p2.5": 45.12, "p97.5": 80.19}},
                {"drug": {"p": 0.0123}},
            ],
            "own_steps": [("add_footnote", [own("At 2.5 years")], {})],
            "steps": [("replace_text", [], {"changes": {rows[1]: "Range"}})],
            "decimal_mark": mark,
        }


# ---- a data frame of the user


def test_numbers_get_a_comma_and_texts_do_not() -> None:
    report = comma(DATA)
    assert cells(report, "dose") == ["1,5", "1234,25", "10"]
    assert cells(report, "count") == ["3", "1200", "7"]
    assert cells(report, "said") == [*DATA["said"]]
    assert cells(report, "name") == [*DATA["name"]]


@pytest.mark.parametrize(
    ("format", "printed"),
    [
        (".2f", "1,50"),
        ("{:.1f} (v1.2)", "1,5 (v1.2)"),
        (".1%", "150,0%"),
        (lambda value: f"{value:.3f}", "1.500"),
    ],
)
def test_a_format_gets_the_comma_and_its_own_words_do_not(
    format: Any, printed: str
) -> None:
    report = comma(DATA).precision(format, columns="dose")
    assert cells(report, "dose")[0] == printed


def test_the_thousands_get_the_point() -> None:
    report = comma(DATA).precision(",.1f", columns="dose")
    assert cells(report, "dose") == ["1,5", "1.234,3", "10,0"]


@pytest.mark.parametrize(
    ("value", "printed"), [(-0.04, "0,0"), (-0.5, "-0,5"), (-0.05, "-0,1")]
)
def test_zero_has_no_minus(value: float, printed: str) -> None:
    data = pd.DataFrame({"a": ["x"], "b": [value]})
    assert cells(comma(data).precision(".1f"), "b") == [printed]


def test_a_text_of_the_user_stays() -> None:
    report = comma(DATA).cells(columns="dose", rows={"count": 3}, text="<2.5")
    assert cells(report, "dose") == ["<2.5", "1234,25", "10"]
    report = report.replace_text({"10": "9.5"})
    assert cells(report, "dose") == ["<2.5", "1234,25", "9.5"]


def test_conditions_read_the_numbers_and_not_the_texts() -> None:
    report = comma(DATA).cells(columns="dose", when=">1000", text="high")
    assert cells(report, "dose") == ["1,5", "high", "10"]


def test_pages_and_sections_are_numbers_too() -> None:
    data = pd.DataFrame({"dose": [0.5, 1.5], "term": ["a", "b"], "n": [1, 2]})
    assert "dose: 0,5" in str(comma(data, pages="dose"))
    assert "1,5" in str(comma(data, row_groups="dose"))


def test_the_last_word_wins() -> None:
    report = comma(DATA)
    assert cells(report.formats(decimal_mark="."), "dose")[0] == "1.5"
    ours = tr.Theme().formats(decimal_mark=",")
    assert cells(tr.Report(DATA).theme(ours), "dose")[0] == "1,5"
    point = tr.Report(DATA).theme(ours).formats(decimal_mark=".")
    assert cells(point, "dose")[0] == "1.5"


def test_both_words_in_one_step() -> None:
    report = (
        tr.Report(DATA).replace_text({"None": "Nothing 0.5"}).formats(decimal_mark=",")
    )
    assert cells(report, "name")[2] == "Nothing 0.5"
    assert cells(report, "dose")[0] == "1,5"


# ---- in line, and in Excel


def test_the_commas_stand_below_each_other() -> None:
    data = pd.DataFrame({"a": [*"xyz"], "b": [5.0, 12.125, 1000.5]})
    point, new = (
        str(tr.Report(data).formats(decimal_mark=mark).cells(align="decimal"))
        for mark in ".,"
    )
    assert re.sub(r"(?<=\d)\.(?=\d)", ",", point) == new
    assert "12,125" in new


def test_three_decimals_are_no_thousands() -> None:
    """All of them alone could be 1,234: the texts do not say which one it is."""
    data = pd.DataFrame({"a": [*"xyz"], "b": [1.125, 12.25, 130.0]})
    made = [
        str(tr.Report(data).precision(f).formats(decimal_mark=mark).cells(align=side))
        for mark, side in ((".", "decimal"), (",", "decimal"))
        for f in (".3g",)
    ]
    assert re.sub(r"(?<=\d)\.(?=\d)", ",", made[0]) == made[1]
    whole = pd.DataFrame({"a": [*"xy"], "b": [1.125, 120]})
    made = [
        str(tr.Report(whole).formats(decimal_mark=mark).cells(align="decimal"))
        for mark in ".,"
    ]
    assert made[0].replace("1.125", "1,125") == made[1]


def test_excel_keeps_real_numbers() -> None:
    point = book(tr.Report(DATA).precision(",.3f", columns="dose"))
    sheet = book(comma(DATA).precision(",.3f", columns="dose"))
    for value in (1.5, 1234.25):
        written = found(sheet, value).number_format
        assert written == found(point, value).number_format
    assert "#,##0.000" in found(sheet, 1234.25).number_format
    assert found(sheet, 1200)
    assert found(sheet, "see 4.5")
    sheet = book(comma(DATA).cells(columns="dose", rows={"count": 3}, text="1.5"))
    written = [c.value for row in sheet.iter_rows() for c in row]
    assert "1.5" in [str(x).strip("\u00a0") for x in written if isinstance(x, str)]


# ---- a table of another package


def test_a_table_is_asked_for_the_other_mark() -> None:
    ages = Ages()
    report = comma(ages)
    assert cells(report, "drug") == ["63,3 (9,1)", "45,1; 80,2", "0,0123"]
    assert cells(report, "other")[0] == "10.5% cream"
    assert "At 2,5 years" in str(report)
    assert "Range" in str(report)  # its own step names the row with a point
    assert ages.asked == [None, ","]


def test_a_table_with_a_comma_is_not_asked_again() -> None:
    ages = Ages(",")
    assert cells(tr.Report(ages), "drug")[0] == "63,3 (9,1)"
    assert cells(comma(ages), "drug")[0] == "63,3 (9,1)"
    assert ages.asked == [None, None]
    back = tr.Report(ages).formats(decimal_mark=".")
    assert cells(back, "drug")[0] == "63.3 (9.1)"


def test_the_words_of_the_report_stay_with_the_new_table() -> None:
    report = comma(tr.Report(Ages()), row_groups="other").precision(mean=".2f")
    assert "63,34 (9,1)" in str(report)
    assert report._ready()[0].says.groups == ("other",)


def test_conditions_read_a_cell_with_a_comma() -> None:
    class Test:
        def __tabreport__(self, decimal_mark: str = ".") -> dict[str, Any]:
            return {
                "data": [{"test": "p", "drug": f"0{decimal_mark}0123"}],
                "numbers": [{"drug": {"p": 0.0123, "df": 1}}],
                "decimal_mark": decimal_mark,
            }

    report = comma(Test()).cells(columns="drug", when=">1", text="large")
    assert cells(report, "drug") == ["0,0123"]


def test_a_theme_and_a_list_reach_the_table() -> None:
    ours = tr.Theme("journal").formats(decimal_mark=",")
    assert "63,3 (9,1)" in str(tr.Report(Ages()).theme(ours))
    assert "0,012" in str(tr.Report(Ages()).theme(ours))  # as journals print it
    both = tr.Report([Ages(), DATA]).formats(decimal_mark=",")
    assert "63,3 (9,1)" in str(both) and "1234,25" in str(both)
    page = tr.one_page([Ages(), DATA]).formats(decimal_mark=",")
    assert "63,3 (9,1)" in str(page) and "1234,25" in str(page)


def test_excel_reads_the_cells_of_a_table() -> None:
    sheet = book(comma(Ages()))
    assert found(sheet, 0.0123).number_format.strip('"\u00a0') == "0.0000"


# ---- what has no number of ours


def test_a_list_leaves_out_what_has_no_numbers() -> None:
    texts = pd.DataFrame({"a": ["x"], "b": ["1.5"]})
    figure, axes = plt.subplots()
    axes.plot([0.5, 1.5])
    parts = [tr.Report(texts), DATA, figure]
    made = str(tr.Report(parts).formats(decimal_mark=","))
    assert "1.5" in made and "1234,25" in made
    page = str(tr.one_page([tr.Report(texts), DATA]).formats(decimal_mark=","))
    assert "1.5" in page and "1234,25" in page
    plt.close(figure)


@pytest.mark.parametrize("step", ["report", "theme"])
def test_finished_texts_cannot_change(step: str) -> None:
    texts = tr.Report(pd.DataFrame({"a": ["x"], "b": ["1.5 (0.2)"]}))
    if step == "theme":  # A theme is for many tables.
        assert "1.5 (0.2)" in str(texts.theme(tr.Theme().formats(decimal_mark=",")))
        return
    with pytest.raises(ReportError, match="no column of numbers"):
        str(texts.formats(decimal_mark=","))


def test_a_figure_has_a_step_of_its_own() -> None:
    figure, _ = plt.subplots()
    with pytest.raises(ReportError, match="for the numbers of a table"):
        str(tr.Report(figure).formats(decimal_mark=","))
    plt.close(figure)


def test_only_two_marks_are_allowed() -> None:
    with pytest.raises(ReportError, match="decimal_mark= must be one of"):
        tr.Report(DATA).formats(decimal_mark=";")  # type: ignore[arg-type]
    with pytest.raises(ReportError, match="takes a dictionary"):
        tr.Report(DATA).replace_text({}).formats(decimal_mark=",")
