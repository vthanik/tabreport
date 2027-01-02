"""A table in Excel: ``.save("table-1.xlsx")``, read back with openpyxl."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import openpyxl
import pandas as pd
import pytest
from examples import EXAMPLES

import tabreport as tr

DATA = pd.DataFrame({"Name": ["Age", "Weight"], "Drug": ["61.3 (9.1)", "70.2 (8.8)"]})


def raw(report: Any) -> bytes:
    out = io.BytesIO()
    report.save(out, format="xlsx")
    return out.getvalue()


def book(report: Any) -> Any:
    return openpyxl.load_workbook(io.BytesIO(raw(report)), rich_text=True)


def sheet(report: Any) -> Any:
    return book(report).active


def texts(sheet: Any) -> list[list[Any]]:
    """The rows that say something, without the spaces that line numbers up."""
    rows = [
        [v.strip("\u00a0\u2007") if isinstance(v, str) else v for v in row if v]
        for row in sheet.values
    ]
    return [row for row in rows if row]


def find(sheet: Any, value: Any) -> Any:
    cells = [c for row in sheet.iter_rows() for c in row if c.value == value]
    assert len(cells) == 1, value
    return cells[0]


def test_titles_headers_rows_and_notes_stand_below_each_other(tmp_path: Path) -> None:
    report = (
        tr.Report(DATA).title("Table 1", "Baseline").add_footnote("SD in brackets.")
    )
    report.save(tmp_path / "t.xlsx")
    one = openpyxl.load_workbook(tmp_path / "t.xlsx").active
    assert texts(one) == [
        ["Table 1"],
        ["Baseline"],
        ["Name", "Drug"],
        ["Age", "61.3 (9.1)"],
        ["Weight", "70.2 (8.8)"],
        ["SD in brackets."],
    ]
    assert one["A1"].value == "Table 1" and one["A1"].font.bold
    assert "A1:B1" in map(str, one.merged_cells.ranges)
    assert one.title == "Table 1"


def test_a_lone_number_is_a_number_and_looks_as_printed() -> None:
    data = pd.DataFrame(
        {"What": ["a", "b", "c", "d"], "v": ["175.0", "8", "-1.25", "0"]}
    )
    one = sheet(tr.Report(data).cells(columns=["v"], align="decimal"))
    cells = {c.value: c for c in one["B"] if isinstance(c.value, int | float)}
    assert sorted(cells) == [-1.25, 0, 8, 175]
    assert "0.0" in cells[175].number_format
    # The spaces that line the points up are in the format, and a minus stands
    # directly before its number.
    shown = cells[-1.25].number_format.split(";")[1]
    assert shown.replace('"', "").strip("\u00a0") == "-0.00"
    assert cells[8].number_format.count("\u00a0") > 0


def test_commas_between_thousands_are_a_number_if_the_column_shows_it() -> None:
    sales = pd.DataFrame({"What": ["a", "b", "c"], "v": [5988, 1234567.891, -1200.5]})
    one = sheet(tr.Report(sales).precision(",.2f", columns="v"))
    cells = [one[f"B{row}"] for row in (2, 3, 4)]
    assert [cell.value for cell in cells] == [5988, 1234567.89, -1200.5]
    assert all("#,##0.00" in cell.number_format for cell in cells)
    # Here the comma can be a decimal comma, and then 1,234 is not 1234.
    german = pd.DataFrame({"What": ["a", "b"], "v": ["1,234", "0,5"]})
    texts = [cell.value for cell in sheet(tr.Report(german))["B"][1:]]
    assert [text.strip("\u00a0") for text in texts] == ["1,234", "0,5"]


@pytest.mark.parametrize(
    "text",
    ["001", "<0.001", "12 (34.5)", "1-2", "1e5", "-0.0", "1,234", "2024-05-01", "34.5%",
     "12345678901234567", ".05", "+3", "TRUE", "=1+1", "#N/A", "@x", "61.3*"],
)  # fmt: skip
def test_everything_else_stays_text(text: str) -> None:
    data = pd.DataFrame({"What": ["a"], "v": [text]})
    cell = sheet(tr.Report(data))["B2"]
    assert str(cell.value).strip("\u00a0") == text and cell.data_type == "s"


def test_a_label_over_several_columns_is_one_cell_with_a_line_below() -> None:
    data = pd.DataFrame({"x": ["a"], "p": ["1"], "q": ["2"], "r": ["3"], "s": ["4"]})
    one = sheet(
        tr.Report(data).column_headers({"x": "x", "p": "p", "Active": ["q", "r", "s"]})
    )
    head = find(one, "Active")
    assert f"C{head.row}:E{head.row}" in map(str, one.merged_cells.ranges)
    for column in "CDE":
        assert one[f"{column}{head.row}"].border.bottom.style


def test_groups_are_indented_and_columns_keep_their_width() -> None:
    demo = tr.data.demographics()
    names = {"placebo": "Placebo", "drug_50": "Drug 50"}
    report = tr.Report(
        demo,
        row_labels="stat_label",
        row_groups="variable",
        columns=["placebo", "drug_50"],
    )
    report = report.column_headers(names)
    one = sheet(report)
    group, inner = one["A2"], one["A3"]
    assert (inner.alignment.indent, group.alignment.indent) == (1, 0)
    widths = report._ready()[0].sheets()[0].widths
    for letter, inches in zip("ABC", widths, strict=True):
        shown = one.column_dimensions[letter].width  # digits of 7 pixels
        assert shown * 7 == pytest.approx(inches * 96, abs=6)


def test_marks_and_other_looks_stay_inside_a_cell() -> None:
    label = tr.markdown("m^2^ and **bold**")
    rich = sheet(tr.Report(DATA).column_headers({"Name": "x", "Drug": label}))[
        "B1"
    ].value
    assert str(rich) == "m2 and bold"
    marked = next(run for run in rich if getattr(run, "text", "") == "2")
    assert marked.font.vertAlign == "superscript"
    assert next(run for run in rich if getattr(run, "text", "") == "bold").font.b


def test_long_text_is_wrapped_and_its_row_is_high_enough() -> None:
    note = "This note is much longer than the table is wide. " * 4
    one = sheet(tr.Report(DATA).add_footnote(note.strip()))
    cell = find(one, note.strip())
    assert cell.alignment.wrap_text
    assert one.row_dimensions[cell.row].height > 3 * 12
    assert not one["A2"].alignment.wrap_text


def test_colours_and_fonts() -> None:
    report = (
        tr.Report(DATA)
        .theme(tr.Theme().font("Arial", fontsize=8))
        .cells(columns=["Drug"], color="#AA0000", background="#EEEEEE", bold=True)
    )
    cell = sheet(report)["B2"]
    assert (cell.font.name, cell.font.sz, cell.font.b) == ("Arial", 8, True)
    assert cell.font.color.rgb == "FFAA0000" and cell.fill.fgColor.rgb == "FFEEEEEE"


def test_paper_and_page_header_are_those_of_the_report() -> None:
    report = tr.Report(DATA).title("Table 1")
    one = sheet(
        report.page(size="a4", orientation="portrait").page_header(
            left="A & B", right="Page {page} of {pages}"
        )
    )
    assert one.page_setup.orientation == "portrait" and one.page_setup.paperSize == 9
    assert one.oddHeader.left.text == "A && B"
    assert one.oddHeader.right.text == "Page &P of &N"
    assert one.print_title_rows == "$1:$3"
    assert not one.sheet_view.showGridLines


@pytest.mark.parametrize(
    ("said", "again"),
    [
        ("Page {table_page}", True),
        ("Page {page}", False),
        ("Page {table_page}, {page} of the file", False),
    ],
)
def test_each_sheet_begins_at_page_1_with_table_page(said: str, again: bool) -> None:
    # Else Excel goes on counting when it prints all sheets of a file.
    both = book(tr.Report([tr.Report(DATA), tr.Report(DATA)]).page_footer(left=said))
    for one in both:
        assert one.page_setup.useFirstPageNumber is (True if again else None)
        assert one.page_setup.firstPageNumber is None  # which means 1


def test_a_long_or_wide_table_is_one_table() -> None:
    data = pd.DataFrame({f"Column {i}": ["1"] * 200 for i in range(30)})
    one = sheet(tr.Report(data))
    assert (one.max_row, one.max_column) == (201, 30)
    assert one.freeze_panes == "A2"


def test_each_value_of_a_page_column_has_a_sheet() -> None:
    long = "A very long name of a parameter (unit)"
    data = pd.DataFrame({"sex": ["F", "F", long], "x": ["a", "b", "c"]})
    report = tr.Report(data, pages="sex").title("Table 1", "Sex: {sex}")
    made = book(report.add_footnote("Note."))
    assert made.sheetnames == ["Table 1 F", "Table 1 A very long name of a"]
    assert [texts(one) for one in made] == [
        [["Table 1"], ["Sex: F"], ["x"], ["a"], ["b"], ["Note."]],
        [["Table 1"], [f"Sex: {long}"], ["x"], ["c"], ["Note."]],
    ]


def test_the_sheets_of_two_tables_with_the_same_pages() -> None:
    def table(*title: str) -> tr.Report:
        data = pd.DataFrame({"sex": ["F", "M"], "x": ["a", "b"]})
        return tr.Report(data, pages="sex").title(*title)

    made = book(
        tr.Report(
            [
                table("Table 14.1.2", "Age"),
                table("Listing 16.2.7-a: Serious events"),
                table("Figure 3. Table 4 again"),
                table("Patients in 2024"),
                table("Table of visits"),
                tr.Report(DATA).title("Table 14.1.3", "Sex"),
            ]
        )
    )
    assert made.sheetnames == [
        *("Table 14.1.2 F", "Table 14.1.2 M"),
        *("Listing 16.2.7-a F", "Listing 16.2.7-a M"),
        *("Figure 3 F", "Figure 3 M"),
        *("F", "M", "F (2)", "M (2)"),
        "Table 14.1.3",
    ]


def test_long_page_values_keep_the_number_of_the_table() -> None:
    values = ["Systolic blood pressure, sitting", "Systolic blood pressure, standing"]
    data = pd.DataFrame({"p": values, "x": ["a", "b"]})
    names = book(tr.Report(data, pages="p").title("Table 14.2.11")).sheetnames
    assert names == ["Table 14.2.11 Systolic blood", "Table 14.2.11 Systolic (2)"]


@pytest.mark.parametrize(
    "title, want",
    [
        ("Table 14.1.1 A", "Table 14.1.1 A F"),
        ("Table 14.1.1 B: Age", "Table 14.1.1 B F"),
        ("Table 14.1.1 A comparison", "Table 14.1.1 F"),
        ("Tabelle 14.1.2 Alter", "Tabelle 14.1.2 F"),
        ("Tableau 3", "Tableau 3 F"),
        ("Abbildung 3: Alter", "Abbildung 3 F"),
        ("Top 10 events", "F"),
        ("Age in 2024", "F"),
        # Without room for both, the value says more: else "(2)" and "(3)" do.
        ("Table 14.1.1.1.1.1.1.1.1.1.1.11", "F"),
    ],
)
def test_the_number_of_a_table_in_the_name_of_a_sheet(title: str, want: str) -> None:
    data = pd.DataFrame({"sex": ["F", "M"], "n": [1, 2]})
    names = book(tr.Report(data, pages="sex").title(title)).sheetnames
    assert names == [want, want[:-1] + "M"]


def test_two_long_values_have_sheets_of_their_own() -> None:
    values = ["A very long name of a parameter, unit 1", "A very long name of a param"]
    values += ["A very long name of a parameter, unit 2", "a VERY long name of a param"]
    data = pd.DataFrame({"p": values, "x": list("abcd")})
    made = book(tr.Report(data, pages="p"))
    assert len({name.lower() for name in made.sheetnames}) == 4
    assert [texts(one)[-1] for one in made] == [["a"], ["b"], ["c"], ["d"]]


def test_several_reports_are_several_sheets_with_names_that_excel_takes() -> None:
    titles = ["Table 1/2: [a]", "table 1 2 a", "History", "A very long title " * 5, "'"]
    names = book(tr.Report([tr.Report(DATA).title(t) for t in titles])).sheetnames
    assert len({name.lower() for name in names}) == 5
    for name in names:
        assert 0 < len(name) <= 31 and not set(name) & set("[]:*?/\\")
        assert name.lower() != "history" and name.strip("'") == name
    assert sheet(tr.Report(DATA)).title == "Table"


def test_a_figure_and_a_page_with_parts() -> None:
    drawn, axes = plt.subplots(figsize=(4, 7))
    axes.plot([1, 2])
    figure = tr.Report(drawn).title("Figure 1").page(orientation="portrait")
    one = sheet(figure)
    (picture,) = one._images
    start, end = picture.anchor._from, picture.anchor.to
    between = range(start.row + 1, end.row + 1)
    high = sum(one.row_dimensions[i].height for i in between)
    high += (end.rowOff - start.rowOff) / 12700
    # As high as on paper, though no row of Excel is higher than 409 points.
    image = figure._ready()[0].sheets()[0].body[0].cells[0].text[0].image
    assert image is not None and image.height > 409
    assert high == pytest.approx(image.height, abs=3)
    assert max(row.height or 0 for row in one.row_dimensions.values()) <= 409
    page = tr.one_page([figure, tr.Report(DATA)]).title("Both")
    made = book(page)
    assert len(made.sheetnames) == 2
    assert all(texts(s)[0] == ["Both"] for s in made)


def test_a_great_tables_table() -> None:
    great = pytest.importorskip("great_tables")
    table = great.GT(DATA).tab_header("Table 1", "Baseline").tab_source_note("SD.")
    said = texts(sheet(tr.Report(table)))
    assert said[0] == ["Table 1"] and said[-1] == ["SD."]


def test_the_same_table_gives_the_same_file() -> None:
    report = tr.Report(DATA).title("Table 1")
    assert raw(report) == raw(report)
    with zipfile.ZipFile(io.BytesIO(raw(report))) as made:
        core = made.read("docProps/core.xml").decode()
    assert "<dc:title>Table 1</dc:title>" in core and "1980-01-01" in core


def test_too_much_for_excel_says_so() -> None:
    data = pd.DataFrame({"x": ["a" * 40_000]})
    with pytest.raises(tr.ReportError, match=r"32,767"):
        raw(tr.Report(data))


def printed(cell: Any) -> str:
    """What Excel shows. Excel itself was asked for 210 cells and said the same."""
    value = cell.value
    if isinstance(value, int | float):
        shown = cell.number_format.split(";")[-1 if value < 0 else 0]
        decimals = shown.count("0") - 1
        value = f"{value:.{decimals}f}"
    return "".join(str("" if value is None else value).split())


# The values in ``.frame`` have no marks of notes, which that example is about.
@pytest.mark.parametrize("name", [n for n in EXAMPLES if n != "footnotes-symbols"])
def test_a_sheet_says_what_the_table_says(name: str) -> None:
    report = EXAMPLES[name]()
    every = [row for one in book(report) for row in one.rows]
    rows = [[printed(c) for c in row if printed(c)] for row in every]
    here = iter([row for row in rows if row])
    frame = report.frame
    frame = frame.to_pandas() if hasattr(frame, "to_pandas") else frame
    for values in frame.to_numpy().tolist():
        row = ["".join(v.split()) for v in values if v]
        # The sheet has the numbers of subjects of a page in its header.
        row = [v for v in row if v and not v.startswith("(N=")]
        assert not row or row in here, row


def test_a_cell_with_only_spaces_is_empty() -> None:
    data = pd.DataFrame({"x": ["a", "b"], "v": ["\u00a0\u00a0 ", "12 (3.4)"]})
    one = sheet(tr.Report(data).cells(columns=["v"], background="#EEEEEE"))
    assert one["B2"].value is None and one["B3"].value == "12 (3.4)"
    assert one["B2"].fill.fgColor.rgb == "FFEEEEEE"


def test_numbers_that_we_print_with_a_comma_stay_numbers():
    """1,234 was text beside the number 950, so a sum left the larger one out."""
    data = pd.DataFrame({"site": ["A", "B"], "cost": [950, 1234]})
    report = tr.Report(data).precision(",.0f", columns="cost")
    assert [row[1].value for row in sheet(report).iter_rows(min_row=2)][:2] == [
        950,
        1234,
    ]
    # Typed text can have a decimal comma.
    text = tr.Report(pd.DataFrame({"x": ["0,950", "1,234"]}))
    assert "1,234" in [row[0].value for row in sheet(text).iter_rows()]
