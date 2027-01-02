"""The parts of a table: column headers, row groups, row labels and ``layout=``."""

import io

import pandas as pd
import pytest
from openpyxl import load_workbook
from readers import docx_parts, pdf_lines
from seen import column_headers, pages, table_of, texts
from test_told import Told

import tabreport as tr

DATA = pd.DataFrame(
    {
        "region": ["EU", "EU", "EU", "US"],
        "visit": ["Week 4", "Week 4", "Week 8", "Week 4"],
        "stat": ["n", "Mean", "n", "n"],
        "drug": ["50", "1.5", "48", "30"],
        "placebo": ["52", "2.5", "49", "31"],
    }
)
GROUPS = ["region", "visit"]


def report(**words):
    words = {"row_labels": "stat", "row_groups": GROUPS} | words
    return tr.Report(DATA, **words)


def left(made):
    """The texts at the left, without the two columns of numbers."""
    return [row[:-2] for row in texts(made) if any(row)]


def fat(made):
    """The texts of the body that are bold."""
    return [
        cell.plain.strip()
        for table in pages(made)
        for row in table.body
        for cell in row.cells
        if cell.look.bold and cell.plain.strip()
    ]


# ---- layout= -----------------------------------------------------------------


def test_compact_is_the_default_and_tabular_gives_each_group_a_column():
    assert pages(report(layout="compact")) == pages(report())
    assert column_headers(report())[0] == ["", "drug", "placebo"]
    aside = report(layout="tabular")
    assert column_headers(aside)[0] == ["region", "visit", "", "drug", "placebo"]
    assert left(aside) == [
        ["EU", "Week 4", "n"],
        ["", "", "Mean"],
        ["", "Week 8", "n"],
        ["US", "Week 4", "n"],
    ]


def test_one_group_can_stand_above_and_the_other_in_a_column():
    some = report(layout={"visit": "tabular"})
    assert column_headers(some)[0] == ["visit", "", "drug", "placebo"]
    assert [row[0] for row in texts(some)][:2] == ["EU", "Week 4"]
    both = report(layout={"visit": "tabular", "region": "compact"})
    assert pages(both) == pages(some)


@pytest.mark.parametrize(
    ("words", "message"),
    [
        ({"layout": "tabluar"}, "one of 'compact', 'tabular'"),
        ({"layout": {"visit": "column"}}, "one of 'compact', 'tabular'"),
        ({"layout": {}}, r'Write \{"VISIT": "tabular"\}'),
        ({"layout": {"vist": "tabular"}}, "'vist'.*'visit'"),
        ({"layout": {"region": "tabular"}}, "'visit'.*inside.*'region'|'region'"),
        ({"layout": "tabular", "row_groups": None}, "row_groups="),
    ],
)
def test_wrong_layouts(words, message):
    with pytest.raises(tr.ReportError, match=message):
        texts(report(**words))


def test_a_table_made_by_another_package_has_its_layout_there():
    table = Told(DATA, row_labels="stat", row_groups=GROUPS, layout="tabular")
    assert pages(tr.Report(table)) == pages(report(layout="tabular"))
    with pytest.raises(tr.ReportError, match="where this table is made"):
        tr.Report(table, layout="compact")


# ---- row_groups(repeat=) -------------------------------------------------------

EVERY = [["EU", "Week 4"], ["EU", "Week 4"], ["EU", "Week 8"], ["US", "Week 4"]]


def test_repeat_prints_each_name_on_every_line():
    aside = report(layout="tabular")
    assert [row[:2] for row in left(aside.row_groups(repeat=True))] == EVERY
    assert pages(aside.row_groups(repeat=True).row_groups(repeat=False)) == pages(aside)
    one = left(aside.row_groups("region", repeat=True))
    assert [row[:2] for row in one] == [
        ["EU", "Week 4"],
        ["EU", ""],
        ["EU", "Week 8"],
        ["US", "Week 4"],
    ]
    some = report(layout={"visit": "tabular"}).row_groups(repeat=True)
    assert [row[0] for row in left(some) if row[1:]] == [b for _, b in EVERY]


def test_repeat_in_every_file(made):
    aside = report(layout="tabular").row_groups(repeat=True)
    sheet = load_workbook(io.BytesIO(made(aside, "xlsx"))).worksheets[0]
    rows = [[c.value for c in row[:2]] for row in sheet.iter_rows()]
    assert [row for row in rows if row[1] and row[0] != "region"] == EVERY
    assert sum("Week 4" in one for one in pdf_lines(made(aside, "pdf"))[0]) == 3
    assert made(aside, "html").count(b"Week 4") == 3
    assert docx_parts(made(aside, "docx"))["word/document.xml"].count("Week") >= 4


def test_repeat_leaves_no_empty_row_in_excel(made):
    """An empty row ends a filter."""
    aside = report(layout="tabular").blank_lines(after="visit")
    for made_with, empty in ((aside, True), (aside.row_groups(repeat=True), False)):
        sheet = load_workbook(io.BytesIO(made(made_with, "xlsx"))).worksheets[0]
        rows = [[c.value for c in row] for row in sheet.iter_rows()]
        assert any(not any(row) for row in rows[1:5]) == empty


def test_a_hidden_row_group_goes_in_both_layouts():
    for layout in ("compact", "tabular"):
        made = report(layout=layout).row_groups("visit", visible=False)
        assert "Week" not in repr(made) and "EU" in repr(made)
        assert "Week 4" in repr(made.row_groups("visit", visible=True))


def test_repeat_over_two_pages():
    long = pd.DataFrame({"visit": "Week 4", "row": [f"r{i}" for i in range(90)]})
    words = {"row_groups": "visit", "row_labels": "row", "layout": "tabular"}
    once = tr.Report(long.assign(n="1"), **words)
    for made, want in ((once, 1), (once.row_groups(repeat=True), None)):
        for page in pages(made.page(orientation="landscape")):
            names = [row.cells[0].plain for row in page.body]
            assert names[0] == "Week 4"
            assert names.count("Week 4") == (want or len(names))


def test_repeat_needs_a_column():
    with pytest.raises(tr.ReportError, match='layout="tabular"'):
        texts(report().row_groups(repeat=True))
    with pytest.raises(tr.ReportError, match="'region'"):
        texts(report(layout={"visit": "tabular"}).row_groups("region", repeat=True))


def test_a_theme_can_repeat_the_names_where_they_have_a_column():
    ours = tr.Theme().row_groups(repeat=True)
    assert [row[:2] for row in left(report(layout="tabular").theme(ours))] == EVERY
    assert pages(report().theme(ours)) == pages(report())


# ---- row_groups() and row_labels() by variable and by text -------------------------


def age_and_sex(**words):
    """A table that knows the variable of each row, as tabsummary makes it."""
    data = pd.DataFrame(
        {
            "label": ["Age, mean (SD)", "Sex", "Women", "Men"],
            "deep": [0, 0, 1, 1],
            "n": ["63 (9)", "", "4", "5"],
        }
    )
    variables = {"label": ["AGE", "SEX", "SEX", "SEX"]}
    words = {"row_labels": "label", "indent": "deep", "variables": variables} | words
    return tr.Report(Told(data, **words))


def test_a_group_is_a_name_with_rows_below_it():
    base = age_and_sex()
    assert fat(base.row_groups(bold=True)) == ["Sex"]
    assert fat(base.row_groups("SEX", bold=True)) == ["Sex"]
    assert fat(base.row_groups("Sex", bold=True)) == ["Sex"]
    assert fat(base.row_labels(bold=True)) == ["Age, mean (SD)", "Women", "Men"]
    assert fat(base.row_labels("SEX", bold=True)) == ["Women", "Men"]
    assert fat(base.row_labels("Women", bold=True)) == ["Women"]
    assert fat(base.row_labels(["AGE", "Men"], bold=True)) == ["Age, mean (SD)", "Men"]


@pytest.mark.parametrize(
    ("write", "message"),
    [
        (lambda r: r.row_groups("Women", bold=True), r"row label\. Write \.row_labels"),
        (lambda r: r.row_groups("AGE", bold=True), r"row label\. Write \.row_labels"),
        (lambda r: r.row_labels("Sex", bold=True), r"row group\. Write \.row_groups"),
        (lambda r: r.row_labels("Womn", bold=True), "'Womn'.*'Women'"),
        (lambda r: r.row_groups("SEXX", bold=True), "no row group 'SEXX'.*'Sex'"),
        (lambda r: r.row_groups("SEX", n=False), "for all row groups"),
    ],
)
def test_the_wrong_step_names_the_right_one(write, message):
    with pytest.raises(tr.ReportError, match=message):
        texts(write(age_and_sex()))


def test_a_name_that_is_a_variable_and_a_text_stops():
    both = age_and_sex(variables={"label": ["AGE", "Women", "Women", "Women"]})
    with pytest.raises(tr.ReportError, match="a variable and also a text"):
        texts(both.row_labels("Women", bold=True))


def test_groups_by_the_column_and_by_one_name():
    plain = report().row_groups(bold=False)
    assert fat(plain.row_groups("visit", bold=True)) == ["Week 4", "Week 8", "Week 4"]
    assert fat(plain.row_groups("Week 8", bold=True)) == ["Week 8"]
    assert fat(plain.row_groups(GROUPS, bold=True)) == [
        "EU",
        "Week 4",
        "Week 8",
        "US",
        "Week 4",
    ]


def test_a_new_text_is_no_new_name():
    new = report().row_groups(bold=False).replace_text({"Week 8": "Month 2"})
    assert fat(new.row_groups("Week 8", bold=True)) == ["Month 2"]
    with pytest.raises(tr.ReportError, match="only the new text of 'Week 8'"):
        texts(new.row_groups("Month 2", bold=True))


# ---- header= ---------------------------------------------------------------------


def test_the_header_of_the_row_labels_is_over_the_last_column_at_the_left():
    made = report().row_labels(header="Statistic")
    assert column_headers(made)[0] == ["Statistic", "drug", "placebo"]
    aside = report(layout="tabular").row_labels(header="Statistic")
    aside = aside.column_headers({"visit": "Visit"})
    want = ["region", "Visit", "Statistic", "drug", "placebo"]
    assert column_headers(aside)[0] == want
    assert column_headers(made.row_labels(header=""))[0][0] == ""


def test_without_row_labels_the_first_column_names_the_rows():
    made = tr.Report(DATA[["stat", "drug"]]).row_labels(header="Statistic")
    assert column_headers(made)[0] == ["Statistic", "drug"]


# ---- columns= --------------------------------------------------------------------


def test_columns_say_what_prints_and_in_which_order():
    made = report(columns=["placebo", "drug"])
    assert column_headers(made)[0] == ["", "placebo", "drug"]
    one = report(columns="drug").column_headers({"drug": "Drug"})
    assert column_headers(one)[0] == ["", "Drug"]
    with pytest.raises(tr.ReportError, match="'placebo' is not printed"):
        texts(one.column_headers({"placebo": "Placebo"}))
    with pytest.raises(tr.ReportError, match=r"'drugs'.*'drug'"):
        report(columns=["drugs"])
    for words in ({"columns": ["visit", "drug"]}, {"columns": ["stat"]}):
        with pytest.raises(tr.ReportError, match="in columns="):
            report(**words)


def test_headers_change_no_order():
    made = report().column_headers({"placebo": "Placebo", "drug": "Drug"})
    assert column_headers(made)[0] == ["", "Drug", "Placebo"]


def test_a_header_over_columns_that_are_apart_stops():
    wide = pd.DataFrame({"a1": ["1"], "b": ["2"], "a2": ["3"]})
    over = {"A": {"a1": "Low", "a2": "High"}, "b": "B"}
    with pytest.raises(tr.ReportError, match=r"columns=\['a1', 'a2', 'b'\]"):
        texts(tr.Report(wide).column_headers(over))
    made = tr.Report(wide, columns=["a1", "a2", "b"]).column_headers(over)
    assert [c.columns for c in table_of(made).header[0].cells] == [2, 1]


# ---- replace_text() ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("old", "write"),
    [
        ("Drug", r"\.column_headers\(\{'drug': 'X'\}\)"),
        ("Arm", r"\.column_headers\(\{'X': \{'drug': 'Drug', 'placebo': 'P'\}\}\)"),
        ("Statistic", r"\.row_labels\(header='X'\)"),
    ],
)
def test_a_text_of_a_header_names_the_step_for_it(old, write):
    made = report().column_headers({"Arm": {"drug": "Drug", "placebo": "P"}})
    with pytest.raises(tr.ReportError, match=write):
        texts(made.row_labels(header="Statistic").replace_text({old: "X"}))


def test_the_call_in_that_message_works():
    made = report().column_headers({"Arm": {"drug": "Drug", "placebo": "P"}})
    new = made.column_headers({"X": {"drug": "Drug", "placebo": "P"}})
    assert column_headers(new)[0] == ["", "X"]


def test_a_new_text_can_be_markdown():
    made = report().replace_text({"Mean": tr.markdown("Mean^a^")})
    assert "    Mean\u1d43 " in str(made)


# ---- formats() ---------------------------------------------------------------------


def test_formats_of_the_whole_table():
    data = pd.DataFrame(
        {"row": ["a"], "x": [1.5], "day": pd.to_datetime(["2027-01-02"])}
    )
    made = tr.Report(data, row_labels="row")
    assert texts(made.formats(decimal_mark=",", dates="%d.%m.%Y")) == [
        ["a", "1,5", "02.01.2027"]
    ]
