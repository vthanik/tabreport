"""The agreement with other packages: ``__tabreport__()`` and the steps they borrow."""

import io
import re

import pandas as pd
import polars as pl
import pytest
from great_tables import GT
from openpyxl import load_workbook
from readers import docx_rows, html_rows, pdf_lines, rtf_rows
from seen import Told, column_headers, labels, notes, pages, table_of, texts, titles

import tabreport as tr
from tabreport._look import LookSteps

DATA = pd.DataFrame({"sex": ["F", "M"], "n": ["53", "33"], "p": ["61.6", "38.4"]})
EVENTS = pd.DataFrame(
    {
        "page": ["F", "F", "M", "M"],
        "soc": ["Skin", "Skin", "Skin", "Skin"],
        "term": ["Rash", "Itch", "Rash", "Itch"],
        "level": [0, 1, 0, 1],
        "placebo": ["7 (13.2)", "0", "2 (6.1)", "0 (0.0)"],
        "drug": ["12 (21.8)", "1 (1.8)", "9 (22.0)", "0"],
    }
)
NUMBERS = [
    {"placebo": {"n": 7, "percent": 13.2}, "drug": {"n": 12, "percent": 21.8}},
    {"placebo": {"n": 0, "percent": 0.0}, "drug": {"n": 1, "percent": 1.8}},
    {"placebo": {"n": 2, "percent": 6.06}, "drug": {"n": 9, "percent": 21.95}},
    {"placebo": {"n": 0, "percent": 0.0}, "drug": {"n": 0, "percent": 0.0}},
]


def events(**words):
    said = {
        "row_labels": "term",
        "pages": "page",
        "columns": ["placebo", "drug"],
        "column_headers": {"Arm": {"placebo": "Placebo", "drug": "Drug"}},
        "numbers": NUMBERS,
    }
    return tr.Report(Told(EVENTS, **said, **words))


# ---- what the object says -----------------------------------------------------


@pytest.mark.parametrize("frame", [DATA, pl.from_pandas(DATA), DATA.to_dict("records")])
def test_an_object_with_only_data(frame):
    assert texts(tr.Report(Told(frame))) == [["F", "53", "61.6"], ["M", "33", "38.4"]]


def test_every_argument_and_every_step_has_its_name_as_a_key():
    report = tr.Report(
        Told(
            EVENTS,
            row_labels="term",
            indent="level",
            row_groups=["soc"],
            pages=["page"],
            column_headers={"Arm": {"placebo": "Placebo", "drug": "Drug"}},
            title=["Table 2", "Events"],
            add_footnote=["Safety population."],
            page_header={"left": "ABC"},
            borders="around",
            theme="journal",
        )
    )
    assert titles(report) == ["Table 2. Events"]
    assert column_headers(report) == [["", "Arm"], ["", "Placebo", "Drug"]]
    assert labels(report) == ["page: F", "page: M"]
    first = pages(report)[0]
    *rows, note = first.body
    assert [row.kind for row in rows] == ["group", "body", "body"]
    assert rows[2].cells[0].indent > rows[1].cells[0].indent
    assert note.cells[0].plain == "Safety population."  # the last line of the table
    assert first.page.font == "Times New Roman"
    assert first.page_header[0].left[0].text == "ABC"


def test_one_text_is_one_line():
    report = tr.Report(Told(DATA, title="Table 2", add_footnote="One."))
    assert (titles(report), notes(report)) == (["Table 2"], ["One."])


def test_what_the_user_says_wins_and_leaves_the_object_as_it_is():
    given = Told(EVENTS, title=["Table 2"], add_footnote=["One."], row_labels="term")
    report = tr.Report(given, row_labels="soc").title("Mine").add_footnote("Two.")
    assert titles(report) == ["Mine"]
    assert notes(report) == ["One.", "Two."]
    assert texts(report)[0][0] == "Skin"
    assert titles(tr.Report(given)) == ["Table 2"]


@pytest.mark.parametrize(
    ("said", "message"),
    [
        ({"titles": ["Table 1"]}, "'titles', which is no argument and no step.*title"),
        ({"title": [1]}, r"title\(\)"),
        ({"row_labels": "seks"}, "'sex'"),
        ({"numbers": NUMBERS}, "4 rows, and the data have 2"),
        ({"theme": "clinic"}, "clinical"),
        ({"cells": {"colour": "red"}}, "color"),
    ],
)
def test_a_wrong_key_names_the_object(said, message):
    with pytest.raises(tr.ReportError, match=message):
        tr.Report(Told(DATA, **said))


def test_what_is_no_dictionary():
    class Wrong:
        def __tabreport__(self):
            return DATA

    with pytest.raises(tr.ReportError, match=r"'Wrong' must give a dictionary"):
        tr.Report(Wrong())


def test_a_great_tables_table_or_a_picture_inside(plot, made):
    table = tr.Report(Told(GT(DATA), title=["Table 1"]))
    assert titles(table) == ["Table 1"] and texts(table)[0] == ["F", "53", "61.6"]
    figure = tr.Report(Told(plot, title=["Figure 1"], alt="It goes up.", width=3))
    assert 'alt="It goes up."' in made(figure, "html").decode()
    own = tr.Report(Told(plot, alt="It goes up."), alt="Mine.")
    assert 'alt="Mine."' in made(own, "html").decode()
    with pytest.raises(tr.ReportError, match="numbers are only for a data frame"):
        tr.Report(Told(plot, numbers=[]))


def test_a_finished_report_inside_and_a_report_of_a_report():
    inner = tr.Report(DATA).title("Inner").add_footnote("One.")
    for given in (inner, Told(inner)):
        report = tr.Report(given)
        assert titles(report) == ["Inner"]
        assert titles(report.title("Outer")) == ["Outer"]
    assert notes(tr.Report(Told(inner, title=["Said"]))) == ["One."]
    assert titles(tr.Report(Told(inner, title=["Said"]))) == ["Said"]
    assert titles(inner) == ["Inner"]


def test_objects_in_a_list(plot):
    report = tr.Report([Told(DATA, title=["One"]), Told(plot, title=["Two"]), DATA])
    found = [
        table.titles[0].text[0].text if table.titles else "" for table in pages(report)
    ]
    assert found == ["One", "Two", ""]


# ---- the numbers behind the cells ---------------------------------------------


def bold(report):
    return [
        [bool(cell.look.bold) for cell in row.cells[1:]]
        for table in pages(report)
        for row in table.body
    ]


def test_cells_by_one_of_their_numbers():
    report = events().cells(when={"percent": ">=20"}, bold=True)
    assert bold(report) == [[0, 1], [0, 0], [0, 1], [0, 0]]
    both = events().cells(when={"percent": ">=20", "n": ">10"}, bold=True)
    assert bold(both) == [[0, 1], [0, 0], [0, 0], [0, 0]]
    one = events().cells(rows="Rash", columns="Placebo", when={"n": 7}, bold=True)
    assert bold(one) == [[1, 0], [0, 0], [0, 0], [0, 0]]


def test_cells_with_several_numbers_need_the_name_of_one():
    with pytest.raises(tr.ReportError, match=r'several numbers.*"percent"|percent'):
        pages(events().cells(when=">=20", bold=True))
    with pytest.raises(tr.ReportError, match="'percent'"):
        pages(events().cells(when={"percents": ">=20"}, bold=True))


def test_zero_means_a_count_of_nobody():
    report = events().cells(when="zero", text="0 (0.0)")
    assert [row[1:] for row in texts(report)] == [
        ["7 (13.2)", "12 (21.8)"],
        ["0 (0.0)", "1 (1.8)"],
    ]


def test_zero_is_never_a_minimum_of_0():
    data = pd.DataFrame({"row": ["Min, max", "Women", "0"], "a": ["0, 9", "0", "5"]})
    numbers = [{"a": {"min": 0, "max": 9}}, {"a": {"n": 0}}, {"a": {"n": 5}}]
    report = tr.Report(Told(data, row_labels="row", numbers=numbers))
    got = texts(report.cells(when="zero", text="none"))
    assert got == [["Min, max", "0, 9"], ["Women", "none"], ["0", "5"]]


def test_the_format_of_one_statistic():
    report = events().precision(percent=".0f")
    assert texts(report) == [["Rash", "7 (13)", "12 (22)"], ["Itch", "0", "1 (2)"]]
    # The number itself is rounded, not the printed one: 21.95 and not 22.0.
    second = pages(events().precision(percent=".2f"))[1]
    assert second.body[0].cells[2].plain.replace("\u00a0", "") == "9 (21.95)"
    some = events().precision(rows="Rash", columns="Drug", percent=".0f")
    assert texts(some) == [["Rash", "7 (13.2)", "12 (22)"], ["Itch", "0", "1 (1.8)"]]
    with pytest.raises(tr.ReportError, match="'percent'"):
        pages(events().precision(percentage=".0f"))


def test_the_new_text_of_a_cell_wins_over_its_format_in_any_order():
    report = events().cells(rows="Rash", columns="Drug", text="NE")
    for one in (report.precision(percent=".0f"), report.precision(n=".2f")):
        assert texts(one)[0][2] == "NE"


def test_the_numbers_go_into_a_file_of_their_own(tmp_path):
    events().save(tmp_path / "ae.rtf", data=True)
    names = sorted(path.name for path in tmp_path.iterdir())
    assert names == ["ae-numbers.csv", "ae.csv", "ae.rtf"]
    found = pd.read_csv(tmp_path / "ae-numbers.csv", encoding="utf-8-sig")
    assert list(found.columns) == ["page", "row", "column", "statistic", "value"]
    assert len(found) == 4 * 2 * 2
    one = found.query("page == 'M' and row == 'Rash' and column == 'Arm | Drug'")
    assert one.set_index("statistic").value.to_dict() == {"n": 9, "percent": 21.95}


def test_every_number_in_the_file_has_a_name_of_its_own(tmp_path):
    """Else nobody can merge the file to a second calculation."""
    data = pd.DataFrame({
        "part": ["A"] * 5 + ["B"],
        "row": ["Age", "Mean", "Weight", "Mean", "Mean", "Mean"],
        "level": [0, 1, 0, 1, 1, 1],
        "x": ["", "1", "", "2", "3", "4"],
        "p1": ["0.1", "", "", "", "", ""], "p2": ["0.2", "", "", "", "", ""],
    })  # fmt: skip
    numbers = [{"p1": {"p": 0.1}, "p2": {"p": 0.2}}, {"x": {"mean": 1}}, {}]
    numbers += [{"x": {"mean": mean}} for mean in (2, 3, 4)]
    told = Told(
        data, row_labels="row", row_groups="part", indent="level", numbers=numbers
    )
    heads = {"x": "Drug\n(N=5)", "p1": "p-value", "p2": "p-value, adjusted"}
    tr.Report(told).column_headers(heads).save(tmp_path / "a.html", data=True)
    found = pd.read_csv(tmp_path / "a-numbers.csv")
    assert found.drop(columns="statistic").to_numpy().tolist() == [
        ["A", "Age", "p-value", 0.1],
        ["A", "Age", "p-value, adjusted", 0.2],
        ["A", "Age > Mean", "Drug (N=5)", 1],
        ["A", "Weight > Mean", "Drug (N=5)", 2],
        ["A", "Weight > Mean (2)", "Drug (N=5)", 3],
        ["B", "Mean", "Drug (N=5)", 4],
    ]


# ---- the steps of another package ---------------------------------------------


class Table(LookSteps):
    """As in `tabsummary`: only `_add_look`, and the steps are replayed later."""

    __slots__ = ("looks",)

    def __init__(self, looks=()):
        self.looks = looks

    def _add_look(self, name, args, words):
        return Table((*self.looks, (name, args, words)))

    def __tabreport__(self):
        return {"data": DATA, "row_labels": "sex", "steps": self.looks}


STEPS = (
    lambda t: t.title("Table 1"),
    lambda t: t.add_footnote("One.").add_footnote("Two.", rows="F"),
    lambda t: t.page_header(left="ABC").page_footer(right="{page}"),
    lambda t: t.column_headers({"n": "Number"}, n={"Number": 86}),
    lambda t: t.row_labels(header="Sex"),
    lambda t: t.cells(rows="F", bold=True).precision(str, columns="n"),
    lambda t: t.borders("around").blank_lines(visible=False),
    lambda t: t.replace_text({"F": "Women"}).theme("journal"),
    lambda t: t.page(size="a4").page_breaks(repeat_columns="n"),
)


@pytest.mark.parametrize("steps", STEPS)
def test_a_step_records_its_words_and_gives_the_same_table(steps):
    first = Table()
    table = steps(first)
    assert type(table) is Table and first.looks == ()
    # Replayed on a report of the data, as the agreement says.
    report = tr.Report(DATA, row_labels="sex")
    for name, args, words in table.looks:
        report = getattr(report, name)(*args, **words)
    same = steps(tr.Report(DATA, row_labels="sex"))
    assert pages(report) == pages(same) == pages(tr.Report(table))


def test_a_wrong_word_stops_at_once_in_the_other_package_too():
    with pytest.raises(tr.ReportError, match="fontsize"):
        Table().title("T", font_size=8)
    with pytest.raises(tr.ReportError, match="'red1'"):
        Table().cells(color="red1")


def test_it_prints_and_saves_as_a_report_does(tmp_path):
    table = Table().title("Table 1")
    report = tr.Report(DATA, row_labels="sex").title("Table 1")
    assert repr(table) == repr(report)
    assert table._repr_html_() == report._repr_html_()
    assert table.save(tmp_path / "t.docx", tmp_path / "t.rtf") is table
    out = io.BytesIO()
    report.save(out, format="rtf")
    assert (tmp_path / "t.rtf").read_bytes() == out.getvalue()
    assert type(table.to_gt()).__name__ == "GT"
    assert table.pipe(lambda t, x: t.title(x), "Two").looks[-1][1] == ("Two",)


# ---- what a table with sections says about them -------------------------------

VISITS = pd.DataFrame(
    {
        "sex": ["F", "F", "F", "M"],
        "visit": ["Week 4", "Week 4", "Week 8", "Week 4"],
        "stat": ["n", "Mean", "n", "n"],
        "p": ["50", "1.5", "48", "30"],
        "d": ["52", "2.5", "49", "31"],
    }
)
WEEKS = {"p": ["(N=53)"] * 2 + ["", "(N=33)"], "d": ["(N=55)"] * 2 + ["", "(N=41)"]}


def load(raw):
    return load_workbook(io.BytesIO(raw)).worksheets[0].iter_rows()


def visits(data=VISITS, cells=WEEKS, row_groups=("visit",), **said):
    said = {
        "row_labels": "stat",
        "pages": ["sex"],
        "row_groups": list(row_groups),
    } | said
    return tr.Report(Told(data, section_cells={"visit": cells}, **said))


def rows(table):
    return [[cell.plain.strip() for cell in row.cells] for row in table.body]


def test_a_text_for_the_column_of_the_sections_stands_behind_the_name():
    said = {"visit": ["(N=53)"] * 2 + ["", "(N=33)"]}
    first, second = pages(visits(cells=said))
    assert rows(first)[0] == ["Week 4 (N=53)"]
    assert rows(first)[4] == ["Week 8"]
    assert rows(second)[0] == ["Week 4 (N=33)"]
    made = tr.Report(
        Told(VISITS[:3], row_labels="stat", row_groups=["visit"],
             section_cells={"visit": {"visit": said["visit"][:3]}})
    )  # fmt: skip
    assert "Week 4 (N=53)" in made.to_gt().as_raw_html()


def test_the_label_of_a_section_shows_its_numbers_of_subjects():
    first, second = pages(visits())
    assert rows(first) == [
        ["Week 4", "(N=53)", "(N=55)"],
        ["n", "50", "52"],
        ["Mean", "1.5", "2.5"],
        [""],
        ["Week 8"],
        ["n", "48", "49"],
    ]
    assert rows(second)[0] == ["Week 4", "(N=33)", "(N=41)"]
    label = first.body[0]
    assert label.kind == "group"
    assert [cell.look.align for cell in label.cells] == ["left", "center", "center"]
    assert all(cell.look.bold for cell in label.cells)
    # Without any text there, the name still has the whole width.
    assert [cell.columns for cell in first.body[4].cells] == [3]


def test_a_label_that_goes_on_leaves_its_numbers_out():
    mean = pages(visits())[0].body[2]
    assert [[c.plain for c in row.cells] for row in mean.under] == [
        ["Week 4 (continued)"]
    ]


def test_a_section_of_one_row_keeps_its_numbers():
    data = pd.DataFrame({"visit": ["Week 4"], "stat": ["Week 4"], "p": ["50"]})
    without = tr.Report(data, row_labels="stat", row_groups="visit")
    assert rows(table_of(without)) == [["Week 4", "50"]]
    report = visits(data, {"p": ["(N=53)"]}, pages=[])
    assert rows(table_of(report)) == [["Week 4", "(N=53)"], ["Week 4", "50"]]


def test_a_section_without_a_name_keeps_its_numbers():
    cells = {"p": ["(N=33)"], "d": ["(N=41)"]}
    report = visits(VISITS.tail(1).assign(visit=""), cells)
    assert rows(table_of(report)) == [["", "(N=33)", "(N=41)"], ["n", "30", "31"]]


def test_the_look_of_the_label_is_also_that_of_its_numbers():
    report = visits().row_groups(color="red", align="right")
    label = table_of(report).body[0]
    assert {cell.look.color for cell in label.cells} == {"#FF0000"}
    assert [cell.look.align for cell in label.cells] == ["right", "center", "center"]


def test_the_lines_beside_the_numbers_of_a_section():
    report = visits().borders("around", "between columns")
    first = table_of(report)
    lines = [
        [(bool(c.look.border_left), bool(c.look.border_right)) for c in row.cells]
        for row in (first.body[0], first.body[4])
    ]
    assert lines == [[(1, 0), (1, 0), (1, 1)], [(1, 1)]]


def test_the_name_of_a_section_stays_with_its_rows_and_has_room():
    data = VISITS.assign(visit="A long name of a visit")
    cells = {"p": ["(N=53)"] * 4}
    table = table_of(visits(data, cells))
    assert table.body[0].keep
    # 22 letters of Courier New in 9 pt stand in one line of the first column.
    assert table.widths[0] * 72 >= 22 * 9 * 0.6


def test_the_numbers_of_a_section_stay_on_one_line():
    data = VISITS.assign(p="1", d="2")
    long = {name: ["(N=1234567890)"] * 4 for name in ("p", "d")}
    table = table_of(visits(data, long).row_labels(width=5.5))
    points = table.widths[1] * 72 - 2 * table.page.pad_side
    assert points >= 14 * 9 * 0.6  # 14 letters of Courier New in 9 pt.


def test_the_name_of_a_section_reaches_to_the_first_number():
    data = VISITS.assign(soc="Skin")
    cells = {name: ["(N=9)"] * 4 for name in ("p", "d")}
    report = tr.Report(
        Told(
            data,
            row_labels="stat",
            pages=["sex"],
            row_groups=["soc", "visit"],
            section_cells={"soc": cells},
            layout={"visit": "tabular"},
        )
    )
    label = table_of(report).body[0]
    got = [(cell.plain, cell.columns) for cell in label.cells]
    assert got == [("Skin", 2), ("(N=9)", 1), ("(N=9)", 1)]
    # In a data frame each number stands in the column that it belongs to.
    assert list(report.frame.iloc[1]) == ["Skin", "", "(N=9)", "(N=9)"]


def test_a_terminal_shows_the_numbers_of_a_section_below_each_other():
    data = pd.DataFrame(
        {"soc": ["A long name of a class"], "week": ["4"], "stat": ["n"], "p": ["50"]}
    )
    said = {"row_labels": "stat", "row_groups": ["soc", "week"]}
    said["layout"] = {"week": "tabular"}
    said["section_cells"] = {"soc": {"p": ["(N=53)"]}}
    report = tr.Report(Told(data, **said))
    lines = repr(report).splitlines()
    name = next(line for line in lines if "A long name" in line)
    value = next(line for line in lines if "50" in line)
    assert name.index("(N=53)") + 2 == value.index("50")


def test_name_and_number_share_a_cell_if_the_page_has_no_row_labels():
    groups = [["stat", "p"], ["d"]]
    report = visits().page_breaks(column_groups=groups, repeat_columns=[])
    left = next(one for one in pages(report) if len(one.widths) == 2)
    right = next(one for one in pages(report) if len(one.widths) == 1)
    assert rows(left)[0] == ["Week 4", "(N=53)"]
    assert rows(right)[0] == ["Week 4 (N=55)"]
    assert [cell.columns for cell in right.body[0].cells] == [1]
    assert [row.cells[0].plain for row in right.body[2].under] == ["Week 4 (continued)"]


def test_a_section_in_a_column_has_its_number_beside_the_name():
    same = {"p": WEEKS["p"], "d": WEEKS["p"]}
    report = visits(cells=same, layout="tabular")
    first, second = pages(report)
    assert rows(first)[0] == ["Week 4 (N=53)", "n", "50", "52"]
    assert rows(first)[1][0] == "" and rows(first)[3][0] == "Week 8"
    assert rows(second)[0][0] == "Week 4 (N=33)"
    with pytest.raises(
        tr.ReportError, match=r"(?s)'Week 4'.*'\(N=53\)'.*'\(N=55\)'.*layout=.compact"
    ):
        pages(visits(layout="tabular"))


@pytest.mark.parametrize(
    ("said", "message"),
    [
        ({"soc": WEEKS}, "section_cells.*'soc'.*row_groups="),
        ({"visit": {"placebo": [""] * 4}}, "section_cells.*'placebo'"),
        ({"visit": {"p": ["(N=53)"]}}, "'p' has 1 text.*4 rows"),
        ({"visit": {"p": ["(N=53)", "", "", ""]}}, "'Week 4'.*'p'.*same text"),
    ],
)
def test_numbers_of_sections_that_have_no_place(said, message):
    with pytest.raises(tr.ReportError, match=message):
        pages(
            tr.Report(
                Told(
                    VISITS, row_labels="stat", row_groups=["visit"], section_cells=said
                )
            )
        )


@pytest.mark.parametrize(
    ("kind", "read"),
    [
        ("html", lambda raw: html_rows(raw.decode())),
        ("rtf", rtf_rows),
        ("docx", docx_rows),
        ("pdf", lambda raw: [[" ".join(line)] for line in pdf_lines(raw)]),
        ("xlsx", lambda raw: [[c.value for c in r] for r in load(raw)]),
        ("md", lambda raw: [[raw.decode()]]),
    ],
)
def test_every_file_shows_the_numbers_of_a_section(kind, read, made):
    found = [" ".join(str(one) for one in row) for row in read(made(visits(), kind))]
    text = "\n".join(re.sub(r"[\s\u00a0\u2007|*]+", " ", one) for one in found)
    assert "Week 4 (N=53) (N=55)" in text
    assert kind == "xlsx" or "Week 4 (N=33) (N=41)" in text


def test_an_outer_section_has_one_text_for_all_sections_inside_it():
    data = VISITS.assign(soc="Skin")
    said = {"row_labels": "stat", "row_groups": ["soc", "visit"], "pages": ["sex"]}
    said["section_cells"] = {"soc": {"p": ["(N=1)", "(N=1)", "(N=2)", "(N=3)"]}}
    with pytest.raises(tr.ReportError, match=r"'Skin'.*'p'.*same text"):
        pages(tr.Report(Told(data, **said)))


def test_an_empty_list_means_no_pages_and_no_sections():
    report = tr.Report(Told(DATA, row_labels="sex", pages=[], row_groups=()))
    assert labels(report) == [] and texts(report)[0] == ["F", "53", "61.6"]
    assert labels(tr.Report(visits(cells={}), pages=[])) == []


# ---- the names of pages and sections ------------------------------------------


def test_the_names_of_pages_and_sections():
    names = {"sex": "Sex", "visit": "Visit"}
    report = visits(cells={}, labels=names)
    assert labels(report) == ["Sex: F", "Sex: M"]
    assert column_headers(report) == [["", "p", "d"]]
    assert column_headers(visits(cells={}, labels=names, layout="tabular")) == [
        ["Visit", "", "p", "d"]
    ]
    mine = report.column_headers({"sex": "Women or men", "p": "P", "d": "D"})
    assert labels(mine)[0] == "Women or men: F"
    with pytest.raises(tr.ReportError, match=r"labels.*'seks'.*'sex'"):
        visits(labels={"seks": "Sex"})


def ages(**said):
    data = pd.DataFrame({"sex": ["F", "M"], "age": [">=65"] * 2, "stat": "n"})
    data = data.assign(p=["50", "30"])
    return tr.Report(Told(data, row_labels="stat", pages=["sex", "age"], **said))


def test_an_empty_name_of_a_page_leaves_only_its_value():
    want = ["F, Age: >=65", "M, Age: >=65"]
    assert labels(ages(labels={"sex": "", "age": "Age"})) == want
    named = ages(labels={"sex": "Sex", "age": "Age"})
    assert labels(named.column_headers({"sex": "", "p": "Placebo"})) == want
    assert labels(ages(labels={"sex": "", "age": ""})) == ["F, >=65", "M, >=65"]
    # Nothing said is something else: then the name of the column stands there.
    assert labels(ages()) == ["sex: F, age: >=65", "sex: M, age: >=65"]


def test_an_empty_name_of_a_column_prints_no_label():
    said = {"cells": {}, "labels": {"visit": "", "p": "", "d": "Drug"}}
    assert column_headers(visits(**said)) == [["", "", "Drug"]]
    aside = visits(**said, layout="tabular")
    assert column_headers(aside) == [["", "", "", "Drug"]]


@pytest.mark.parametrize(
    ("kind", "read"),
    [
        ("html", lambda raw: [[one] for one in re.split("<[^>]*>", raw.decode())]),
        ("rtf", rtf_rows),
        ("docx", docx_rows),
        ("pdf", lambda raw: [[" ".join(line)] for line in pdf_lines(raw)]),
        ("xlsx", lambda raw: [[c.value for c in r] for r in load(raw)]),
    ],
)
def test_every_file_shows_a_page_without_the_name_of_its_column(kind, read, made):
    raw = made(visits(cells={}, labels={"sex": ""}), kind)
    firsts = [str(row[0] or "").split() for row in read(raw)]
    found = [words[0] for words in firsts if words]
    assert "F" in found and "sex:" not in found
    assert kind == "xlsx" or "M" in found
    if kind == "xlsx":
        assert load_workbook(io.BytesIO(raw)).sheetnames == ["F", "M"]


def test_no_line_about_columns_that_are_not_printed():
    data = VISITS.assign(order=1)
    names = {"p": "Placebo", "d": "Drug"}
    own = tr.Report(data, row_labels="stat", row_groups="visit", pages="sex")
    own = tr.Report(
        data, row_labels="stat", row_groups="visit", pages="sex", columns=["p", "d"]
    )
    assert "Columns not shown: order" in repr(own.column_headers(names))
    report = visits(data, {}, columns=["p", "d"], column_headers=names)
    assert "not shown" not in repr(report)
    # They can still say which rows are meant.
    assert texts(report.cells(rows={"order": 1}, text="x"))[1][1] == "x"


# ---- labels with several lines ----------------------------------------------

GRADES = {
    "Placebo": {"a": "Mild\nn (%)", "b": "Severe\nn (%)"},
    "Drug": {"c": "Mild\nn (%)", "d": "Severe\nn (%)"},
}


def grades():
    data = pd.DataFrame({"row": ["Rash"], "a": ["1"], "b": ["2"], "c": ["3"]})
    data = data.assign(d="4")
    return tr.Report(Told(data, row_labels="row", column_headers=GRADES))


@pytest.mark.parametrize(
    ("name", "wanted"),
    [
        ("Mild", [1, 0, 1, 0]),
        ("mild", [1, 0, 1, 0]),
        ("Mild\nn (%)", [1, 0, 1, 0]),
        ("Placebo > Mild", [1, 0, 0, 0]),
        ("Placebo > Mild\nn (%)", [1, 0, 0, 0]),
        ("Drug", [0, 0, 1, 1]),
    ],
)
def test_a_label_is_found_by_its_first_line_and_by_its_path(name, wanted):
    assert bold(grades().cells(columns=name, bold=True)) == [wanted]


def test_every_step_finds_a_label_by_its_first_line():
    head = table_of(grades().column_headers(columns="Drug > Severe", italic=True))
    assert [bool(c.look.italic) for c in head.header[-1].cells] == [0, 0, 0, 0, 1]
    noted = table_of(grades().add_footnote("One.", columns="Placebo > Severe"))
    assert [c.plain for c in noted.header[-1].cells][2] == "Severe\nn (%)a"
    lines = table_of(grades().borders("left", columns="Drug > Mild"))
    assert [bool(c.look.border_left) for c in lines.body[0].cells] == [0, 0, 0, 1, 0]
    groups = [["Placebo > Mild", "Drug > Mild"], ["Severe"]]
    parts = pages(grades().page_breaks(column_groups=groups))
    assert [rows(part)[0] for part in parts] == [["Rash", "1", "3"], ["Rash", "2", "4"]]


def test_the_whole_label_comes_before_its_first_line():
    data = pd.DataFrame({"row": ["Rash"], "a": ["1"], "b": ["2"]})
    report = tr.Report(data, row_labels="row")
    report = report.column_headers({"a": "Mild", "b": "Mild\nn (%)"})
    assert bold(report.cells(columns="Mild", bold=True)) == [[1, 0]]


def test_a_path_can_name_a_label_over_columns():
    weeks = {"Week 4": {"Placebo": {"a": "Mild\nn"}, "Drug": {"b": "Mild\nn"}}}
    weeks["Week 8"] = {"Placebo": {"c": "Mild\nn"}, "Drug": {"d": "Mild\nn"}}
    report = grades().column_headers(weeks)
    assert bold(report.cells(columns="Week 8 > Placebo", bold=True)) == [[0, 0, 1, 0]]
    assert bold(report.cells(columns="Placebo > Mild", bold=True)) == [[1, 0, 1, 0]]
    head = table_of(report.column_headers(columns="Week 8 > Placebo", italic=True))
    assert [bool(c.look.italic) for c in head.header[1].cells] == [0, 0, 0, 1, 0]
    with pytest.raises(tr.ReportError, match="no column or label 'Week 9 > Drug'"):
        pages(report.cells(columns="Week 9 > Drug", bold=True))


# ---- texts(): a short form is a word of the cells ------------------------------

TIMES = pd.DataFrame(
    {
        "label": ["Median (95% CI)", "Q1, Q3", "NE", "DONE"],
        "state": ["NE", "", "", ""],
        "placebo": ["61.0 (NE)", "55.1, NE", "3 (60.0)", "NE"],
        "drug": ["NE", "NE, NE", "NEW", "0"],
    }
)
SHORT = {"CI": "confidence interval", "NE": "not estimable"}


def times(*notes, frame=TIMES):
    said = {"placebo": "Placebo\nn (%)", "drug": "NE\nn (%)"}
    steps = {"column_headers": said, "add_footnote": [*notes, SHORT]}
    return tr.Report(
        Told(frame, row_labels="label", columns=["placebo", "drug"], **steps)
    )


def test_a_short_form_changes_inside_the_cells_and_in_its_explanation():
    report = times().replace_text({"NE": "NR"})
    assert texts(report) == [
        ["Median (95% CI)", "61.0 (NR)", "NR"],
        ["Q1, Q3", "55.1, NR", "NR, NR"],
        ["NE", "3 (60.0)", "NEW"],  # a row called NE, such as a state, stays
        ["DONE", "NR", "0"],
    ]
    assert column_headers(report) == [["", "Placebo\nn (%)", "NE\nn (%)"]]
    said = "Abbreviations: CI, confidence interval; NR, not estimable."
    assert notes(report) == [said]
    # What the user explains wins, and a second call goes on.
    own = report.add_footnote({"NR": "not reached"})
    assert notes(own) == ["Abbreviations: CI, confidence interval; NR, not reached."]
    again = report.replace_text({"NE": "-"})
    assert texts(again)[1] == ["Q1, Q3", "55.1, -", "-, -"]
    assert notes(again) == ["Abbreviation: CI, confidence interval."]


@pytest.mark.parametrize(
    ("new", "cell"),
    [("-", "61.0 (-)"), ("", "61.0"), ("not estimable", "61.0 (not estimable)")],
)
def test_a_text_that_needs_no_explanation_takes_its_line_away(new, cell):
    report = times().replace_text({"NE": new})
    assert texts(report)[0][1] == cell
    assert notes(report) == ["Abbreviation: CI, confidence interval."]


def test_a_short_form_that_no_cell_holds_is_changed_only_as_a_whole():
    data = TIMES.assign(placebo="1", drug="2")
    report = times(frame=data).replace_text({"NE": "Nebraska"})
    assert [row[0] for row in texts(report)][2] == "Nebraska"
    assert "NE, not estimable" in notes(report)[0]


def test_the_cells_of_a_plain_data_frame_change_only_as_a_whole():
    # Nobody knows whether NE is a result here, or a state.
    report = tr.Report(TIMES[["label", "placebo"]], row_labels="label")
    report = report.add_footnote({"NE": "not estimable"}).replace_text({"NE": "-"})
    assert [row[1] for row in texts(report)] == [
        "61.0 (NE)",
        "55.1, NE",
        "3 (60.0)",
        "-",
    ]


# ---- texts(): one line of a label --------------------------------------------


def test_one_line_of_a_label_is_a_text():
    with pytest.raises(
        tr.ReportError, match=r"'n \(%\)' prints in a header.*'NE\\nPatients, n"
    ):
        pages(times().replace_text({"n (%)": "Patients, n (%)"}))
    # Every step still finds the column.
    assert texts(times().cells(columns="Placebo", rows="DONE", text="9"))[3][1] == "9"


def test_a_line_below_n_and_a_line_above_the_rows_are_texts():
    n = {"columns": ["placebo"], "n": {"Placebo": 5}, "n_text": "(N={n})\nn (%)"}
    said = Told(
        TIMES[["label", "placebo"]],
        row_labels="label",
        steps=[
            ("column_headers", ({"placebo": "Placebo"},), {}),
            ("column_headers", (), n),
            ("row_labels", (), {"header": "Class\n  Term"}),
        ],
    )
    report = tr.Report(said)
    assert column_headers(report) == [["Class\n  Term", "Placebo\n(N=5)\nn (%)"]]
    new = report.column_headers(n_text="(N={n})\nSubjects")
    new = new.row_labels(header="Class\n  Preferred term")
    assert column_headers(new) == [
        ["Class\n  Preferred term", "Placebo\n(N=5)\nSubjects"]
    ]
    with pytest.raises(tr.ReportError, match=r"no cell, name or note is '\(N="):
        pages(report.replace_text({"(N={n})": "n={n}"}))


def test_a_text_that_is_in_no_line_still_stops():
    with pytest.raises(tr.ReportError, match=r"'DON'.*Did you mean 'DONE'"):
        pages(times().replace_text({"DON": "x"}))


def test_an_underscore_stands_for_the_space_of_a_statistic():
    data = pd.DataFrame({"label": ["AUC"], "drug": ["12.3"]})
    told = Told(
        data, row_labels="label", numbers=[{"drug": {"geometric mean": 12.345}}]
    )
    assert texts(tr.Report(told).precision(geometric_mean=".2f")) == [["AUC", "12.35"]]


# ---- what the object does by itself, and what the user says ----------------------

ARMS = pd.DataFrame(
    {"label": ["n", "Mean"], "placebo": ["5", "1.2"], "drug": ["6", "2"]}
)


def arms(*steps):
    """A table that prints N and the name of its statistic below its labels."""
    labels = {"placebo": "Placebo", "drug": "Drug"}
    n = {"n": {"Placebo": 5, "Drug": 6}, "n_text": "(N={n})\nMean (SD)"}
    own = [("column_headers", (labels,), {}), ("column_headers", (), n)]
    return Told(ARMS, row_labels="label", own_steps=own, steps=[*steps])


def test_without_n_the_line_below_it_stays():
    plain = [["", "Placebo\nMean (SD)", "Drug\nMean (SD)"]]
    for report in (
        tr.Report(arms(("column_headers", (), {"n": False}))),
        tr.Report(arms()).column_headers(n=False),
        tr.Report([arms()]).column_headers(n=False),
    ):
        assert column_headers(report) == plain
    some = tr.Report(arms()).column_headers(n=False, columns="Drug")
    assert column_headers(some) == [
        ["", "Placebo\n(N=5)\nMean (SD)", "Drug\nMean (SD)"]
    ]


def test_another_text_for_n_keeps_the_line_below_it():
    want = [["", "Placebo\n5 subjects\nMean (SD)", "Drug\n6 subjects\nMean (SD)"]]
    said = ("column_headers", (), {"n_text": "{n} subjects"})
    for report in (
        tr.Report(arms(said)),
        tr.Report(arms()).column_headers(n_text="{n} subjects"),
        tr.Report([arms()]).column_headers(n_text="{n} subjects"),
        tr.Report(arms()).column_headers(n_text="{n} subjects\nMean (SD)"),
    ):
        assert column_headers(report) == want


def test_a_theme_keeps_the_line_below_n_too():
    ours = tr.Theme("journal").column_headers(n_text="N = {n}")
    want = [["", "Placebo\nN = 5\nMean (SD)", "Drug\nN = 6\nMean (SD)"]]
    assert column_headers(tr.Report(arms()).theme(ours)) == want
    assert column_headers(tr.Report([arms()]).theme(ours)) == want
    new = tr.Report(arms()).theme(ours).column_headers(n_text="N = {n}\nAverage")
    assert column_headers(new)[0][1] == "Placebo\nN = 5\nAverage"


def test_a_text_for_one_label_keeps_the_line_below_n():
    report = tr.Report(arms()).column_headers(columns="Drug", n_text="all {n}")
    want = [["", "Placebo\n(N=5)\nMean (SD)", "Drug\nall 6\nMean (SD)"]]
    assert column_headers(report) == want


def test_a_label_with_n_keeps_the_line_below_it():
    report = tr.Report(arms()).column_headers({"placebo": "Placebo (N={n})"})
    want = [["", "Placebo (N=5)\nMean (SD)", "Drug\n(N=6)\nMean (SD)"]]
    assert column_headers(report) == want


def test_a_theme_can_print_no_n_in_any_table():
    none = tr.Theme().column_headers(n=False)
    report = tr.Report(arms()).theme(none)
    assert column_headers(report) == [["", "Placebo\nMean (SD)", "Drug\nMean (SD)"]]
    # What a table says itself wins, wherever its step stands.
    said = tr.Report(arms()).column_headers(n_text="N={n}").theme(none)
    assert column_headers(said) == [
        ["", "Placebo\nN=5\nMean (SD)", "Drug\nN=6\nMean (SD)"]
    ]
    own = report.column_headers(n={"Placebo": 7}, columns="Placebo")
    assert column_headers(own) == [["", "Placebo\n(N=7)\nMean (SD)", "Drug\nMean (SD)"]]
    inside = report.column_headers({"drug": "Drug, N={n}"})
    assert column_headers(inside) == [
        ["", "Placebo\nMean (SD)", "Drug, N=6\nMean (SD)"]
    ]
    plain = tr.Report(ARMS, row_labels="label").theme(none)
    assert column_headers(plain) == [["", "placebo", "drug"]]
    with pytest.raises(tr.ReportError, match="belongs to one table"):
        tr.Theme().column_headers(n={"Placebo": 5})


def test_a_step_of_a_list_wins_over_what_the_object_does_by_itself():
    own = ("column_headers", (), {"n_text": "n={n}"})
    both = tr.Report([arms(own), arms()]).column_headers(n_text="{n} subjects")
    one, two = (page.says for page in both._ready())
    assert one.n["placebo"] == ("n=5\nMean (SD)",)  # it said so itself
    assert two.n["placebo"] == ("5 subjects\nMean (SD)",)


@pytest.mark.parametrize(
    ("step", "right"),
    [
        (("titel", ("Table 1",), {}), "no step 'titel'. Did you mean 'title'"),
        (("save", ("t.pdf",), {}), "no step 'save'"),
        (("title", "Table 1"), "a step is its name, a list of texts and a dictionary"),
        (("title", ("Table 1",), None), "a step is its name"),
        ("title", "a step is its name"),
    ],
)
def test_a_wrong_step_names_the_object_that_gave_it(step, right):
    for words in ({"steps": [step]}, {"own_steps": [step]}):
        with pytest.raises(tr.ReportError) as error:
            tr.Report(Told(ARMS, row_labels="label", **words))
        assert str(error.value).startswith("__tabreport__() of 'Told': ")
        assert right in str(error.value)


def test_a_plain_data_frame_has_no_line_of_its_own_below_n():
    report = tr.Report(ARMS, row_labels="label").column_headers(
        n={"placebo": 5, "drug": 6}, n_text="(N={n})\nMean (SD)"
    )
    assert column_headers(report.column_headers(n_text="{n}"))[0][1] == "placebo\n5"
    assert column_headers(report.column_headers(n=False))[0][1] == "placebo"


# ---- rows by the names that the object knows --------------------------------------


def test_the_object_can_find_a_row_by_another_name():
    def find(name):
        return [1] if name == "Week 8 > Average" else []

    report = tr.Report(Told(ARMS, row_labels="label", find_rows=find))
    for one in (
        report.cells(rows="Week 8 > Average", columns="placebo", text="x"),
        tr.Report([report]).cells(rows="Week 8 > Average", columns="placebo", text="x"),
    ):
        assert texts(one) == [["n", "5", "6"], ["Mean", "x", "2"]]
    with pytest.raises(tr.ReportError, match="there is no row 'Week 9 > Average'"):
        pages(report.cells(rows="Week 9 > Average", bold=True))


def test_a_message_has_no_name_that_only_the_object_knows():
    report = tr.Report(arms())
    groups = [["Placebo"], ["Drug"]]
    with pytest.raises(tr.ReportError) as found:
        pages(report.page_breaks(column_groups=groups, repeat_columns=[]))
    assert "leaves out the row labels" in str(found.value)
    assert "'label'" not in str(found.value)
    with pytest.raises(tr.ReportError, match="leaves out 'drug'"):
        pages(report.page_breaks(column_groups=[["Placebo"]]))


def test_a_condition_fits_only_rows_about_the_column():
    data = pd.DataFrame(
        {
            "label": ["Age", "Asian", "Not known"],
            "race": ["", "Asian", "Not known"],
            "p": ["54", "1", "2"],
        }
    )
    told = {"row_labels": "label", "row_values": {"race": "Not known"}}

    def left(wanted):
        report = tr.Report(Told(data, **told))
        (page,) = pages(report.cells(rows={"race": wanted}, visible=False))
        return [row[0] for row in rows(page)]

    assert left(None) == left("Not known") == ["Age", "Asian"]
    assert left("not missing") == left("!=Not known") == ["Age", "Not known"]
    assert left("!=Asian") == ["Age", "Asian"]
    assert left(["Asian", None]) == ["Age"]
