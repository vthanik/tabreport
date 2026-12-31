"""The agreement with other packages: ``__tabreport__()`` and the steps they borrow."""

import io

import pandas as pd
import polars as pl
import pytest
from great_tables import GT
from seen import Told, headings, labels, notes, pages, texts, titles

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
        "column_headings": {"Arm": {"placebo": "Placebo", "drug": "Drug"}},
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
            sections=["soc"],
            pages=["page"],
            column_headings={"Arm": {"placebo": "Placebo", "drug": "Drug"}},
            title=["Table 2", "Events"],
            add_footnote=["Safety population."],
            page_header={"left": "ABC"},
            borders="around",
            theme="journal",
        )
    )
    assert titles(report) == ["Table 2", "Events"]
    assert notes(report) == ["Safety population."]
    assert headings(report) == [["", "Arm"], ["", "Placebo", "Drug"]]
    assert labels(report) == ["page: F", "page: M"]
    first = pages(report)[0]
    assert [row.kind for row in first.body] == ["group", "body", "body"]
    assert first.body[2].cells[0].indent > first.body[1].cells[0].indent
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
    lambda t: t.column_headings({"n": "Number"}, n={"Number": 86}),
    lambda t: t.row_labels("Sex"),
    lambda t: t.cells(rows="F", bold=True).precision(str, columns="n"),
    lambda t: t.borders("around").blank_lines(visible=False),
    lambda t: t.texts({"F": "Women"}).theme("journal"),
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
    assert type(table.to_great_tables()).__name__ == "GT"
    assert table.pipe(lambda t, x: t.title(x), "Two").looks[-1][1] == ("Two",)
