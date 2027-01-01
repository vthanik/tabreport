"""Several variables of a record in one column: ``"joined"`` of an object."""

import datetime as dt

import pandas as pd
import pytest
from openpyxl import load_workbook
from readers import docx_rows, pdf_lines, rtf_rows
from seen import Told, looks
from seen import column_labels as labels_of
from seen import texts as texts_of

import tabreport as tr

DATA = pd.DataFrame(
    {
        "id": ["S1", "S1", "S2"],
        "arm": ["Drug", "Drug", "Drug"],
        "start": pd.to_datetime(["2027-01-02", "2027-01-05", "2027-01-07"]),
        "end": pd.to_datetime(["2027-01-03", None, None]),
        "dose": [1.25, 2.5, None],
        "term": ["Rash", "Itch", "Cough"],
    }
)
LABELS = {
    "id": "Patient",
    "arm": "Arm",
    "start": "Start",
    "end": "End",
    "dose": "Dose",
    "term": "Event",
}


def texts(report):
    """The body without the empty lines between two sections."""
    return [row for row in texts_of(report) if any(row)]


def column_labels(report):
    return labels_of(report)[0]


def report(**words):
    said = {
        "joined": {"who": ["id", "arm"], "when": ["start", "end", "dose"]},
        "labels": LABELS,
        "sections": "who",
        "own_steps": [("section_labels", (), {"own_column": True})],
    }
    return tr.Report(Told(DATA, **(said | words)))


def test_the_values_and_the_labels_stand_below_each_other():
    assert column_labels(report()) == [
        "Patient/\nArm",
        "Start/\nEnd/\nDose",
        "Event",
    ]
    assert texts(report()) == [
        ["S1/\nDrug", "2027-01-02/\n2027-01-03/\n1.25", "Rash"],
        ["", "2027-01-05/\n/\n2.5", "Itch"],
        ["S2/\nDrug", "2027-01-07/\n/", "Cough"],
    ]


def test_a_cell_without_any_value_is_empty():
    data = DATA.assign(start=pd.NaT, end=pd.NaT, dose=None)
    made = tr.Report(Told(data, joined={"when": ["start", "end", "dose"]}))
    assert [row[2] for row in texts(made)] == ["", "", ""]


@pytest.mark.parametrize("sections", ["who", "sex"])
def test_a_section_without_any_value_is_named(sections):
    """An empty line stands above every record, so nothing else would mark it."""
    data = DATA.assign(
        id=["S1", "S1", None], arm=["Drug", "Drug", None], sex=["F", "F", None]
    )
    words = {"joined": {"who": ["id", "arm"], "when": ["start", "end"]}}
    steps = [("section_labels", (), {"own_column": True})]
    lines = {"empty_lines": {1: True, 2: True}, "own_steps": steps}
    made = tr.Report(Told(data, sections=sections, **words, **lines))
    first = "S1/\nDrug" if sections == "who" else "F"
    assert [row[0] for row in texts(made)] == [first, "", "Missing"]


def test_dates_and_decimals_reach_each_variable():
    made = report().texts(dates="%d%b%Y").precision(".2f", columns="dose")
    assert texts(made)[0][1] == "02Jan2027/\n03Jan2027/\n1.25"
    assert texts(made.precision(".1f"))[1][1] == "05Jan2027/\n/\n2.5"


def test_the_decimal_comma_reaches_each_variable():
    assert texts(report().texts(decimal_mark=","))[0][1].endswith("\n1,25")


def test_a_text_for_one_variable():
    assert texts(report().cells(when="missing", text="-"))[2][1] == "2027-01-07/\n-/\n-"
    one = report().cells(columns="end", when="missing", text="Ongoing")
    assert texts(one)[2][1] == "2027-01-07/\nOngoing/\n"[:-1]
    assert texts(report().texts({"Drug": "Cream"}))[0][0] == "S1/\nCream"


def test_a_step_finds_the_column_by_each_of_its_variables():
    for name in ("end", "End"):
        made = report().cells(columns=name, visible=False)
        assert column_labels(made) == ["Patient/\nArm", "Event"]


def test_a_new_label_for_one_variable_leaves_the_others():
    made = report().column_labels({"end": "Last day", "term": "Term"})
    assert column_labels(made) == ["Patient/\nArm", "Start/\nLast day/\nDose", "Term"]


def test_a_condition_reads_the_data_of_one_variable():
    made = report().cells(rows={"dose": ">2"}, columns="term", text="high")
    assert [row[2] for row in texts(made)] == ["Rash", "high", "Cough"]


def test_the_look_of_a_cell_follows_any_of_its_variables():
    bold = report().cells(columns="end", when="missing", bold=True)
    assert [row[1] for row in looks(bold, "bold") if len(row) == 3][1] is True


def test_a_section_is_new_if_any_of_its_variables_is_new():
    two = report(joined={"who": ["arm", "id"]}, labels={})
    assert [row[0] for row in texts(two)] == ["Drug/\nS1", "", "Drug/\nS2"]


def test_a_date_in_a_wrong_format_still_stops():
    bare = tr.Report(Told(DATA[["id", "term"]], joined={"x": ["id", "term"]}))
    with pytest.raises(tr.ReportError, match="no column of dates"):
        texts(bare.texts(dates="%d%b%Y"))


def test_every_file_has_all_lines(tmp_path):
    made = report().texts(dates="%d%b%Y")
    names = [tmp_path / f"a.{kind}" for kind in ("pdf", "docx", "rtf", "xlsx")]
    made.save(*names)
    flat = str(pdf_lines(names[0].read_bytes()))
    assert "02Jan2027/" in flat and "03Jan2027/" in flat
    for read, name in ((docx_rows, names[1]), (rtf_rows, names[2])):
        assert "03Jan2027/" in str(read(name.read_bytes()))
    cells = [c for row in load_workbook(names[3]).active.iter_rows() for c in row]
    held = next(c for c in cells if str(c.value).startswith("02Jan2027"))
    assert held.value == "02Jan2027/\n03Jan2027/\n1.25"
    assert held.alignment.wrap_text


@pytest.mark.parametrize(
    "said",
    [
        {"when": ["start", "ende"]},
        {"when": "start"},
        {"when": ["start"]},
        {"term": ["start", "end"]},
        {"when": ["start", "end"], "why": ["end", "term"]},
        [["start", "end"]],
    ],
)
def test_a_wrong_name_stops(said):
    with pytest.raises(tr.ReportError, match="joined"):
        report(joined=said, sections=None, own_steps=[])


def test_dates_print_as_dates_without_a_format():
    assert dt.date(2027, 1, 2).isoformat() in texts(report())[0][1]
