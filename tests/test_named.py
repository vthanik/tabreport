"""A dictionary of tables: a file for each name, one for all, and none if one fails."""

import os
import pickle

import pandas as pd
import pytest
from matplotlib.figure import Figure
from seen import Told, notes, pages, texts

import tabreport as tr

AGE = pd.DataFrame({"stat": ["n", "Mean"], "drug": ["90", "63.3"]})
SEX = pd.DataFrame(
    {"sex": ["F", "M"], "stat": ["n", "n"], "drug": ["53", "37"], "low": [1, 2]}
)


def age():
    return tr.Report(AGE, row_labels="stat").title("Age")


def sex():
    return tr.Report(SEX, row_labels="stat", pages="sex").title("Sex")


def wrong(title="Wrong"):
    return tr.Report(AGE, row_labels="stat").title(title).cells(rows="Mode", bold=True)


def too_high():
    """It fails only when it is laid out on paper."""
    return tr.one_page([pd.DataFrame({"n": range(200)})])


def files(folder):
    return sorted(one.name for one in folder.iterdir())


def test_each_name_is_a_file_and_one_file_holds_all(tmp_path):
    report = tr.Report({"t_1": age(), "t_2": sex()})
    report.save(*(tmp_path / one for one in ("{name}.md", "{name}.rtf", "all.md")))
    assert files(tmp_path) == ["all.md", "t_1.md", "t_1.rtf", "t_2.md", "t_2.rtf"]
    one, two, every = (
        (tmp_path / f"{name}.md").read_text("utf-8") for name in ("t_1", "t_2", "all")
    )
    assert "63.3" in one and "37" not in one
    assert "37" in two and "53" in two and "63.3" not in two
    assert all(number in every for number in ("63.3", "53", "37"))


def test_a_name_is_for_anything_that_a_report_takes(tmp_path):
    given = {"data": AGE, "plot": Figure(), "list": [AGE, sex()], "none": Told(AGE)}
    tr.Report(given).save(tmp_path / "{name}.html")
    assert files(tmp_path) == ["data.html", "list.html", "none.html", "plot.html"]
    assert "53" in (tmp_path / "list.html").read_text("utf-8")


def test_a_step_is_for_all_tables_and_the_names_stay(tmp_path):
    report = tr.Report({"a": age(), "b": sex()}).add_footnote("Draft.")
    report.theme("journal").save(tmp_path / "{name}.md")
    assert files(tmp_path) == ["a.md", "b.md"]
    assert notes(report) == ["Draft."]
    assert [one.page.orientation for one in pages(report.theme("journal"))] == [
        "portrait"
    ] * 3


def test_the_name_and_a_page_column_together(tmp_path):
    some = tr.Report({"a": sex(), "b": sex().title("Other")})
    some.save(tmp_path / "{name}_{sex}.md")
    assert files(tmp_path) == ["a_F.md", "a_M.md", "b_F.md", "b_M.md"]
    assert "Other" in (tmp_path / "b_M.md").read_text("utf-8")
    assert "53" not in (tmp_path / "b_M.md").read_text("utf-8")


def test_the_printed_values_have_the_names_too(tmp_path):
    report = tr.Report({"a": age(), "b": sex()})
    report.save(tmp_path / "{name}.md", data=True)
    assert files(tmp_path) == ["a.csv", "a.md", "b.csv", "b.md"]
    report.save(tmp_path / "all.md", data=tmp_path / "{name}.json")
    assert files(tmp_path)[:3] == ["a.csv", "a.json", "a.md"]
    assert "63.3" in (tmp_path / "a.json").read_text("utf-8")


# ---- one table fails -----------------------------------------------------------


def test_no_file_is_written_if_one_table_fails_and_all_are_listed(tmp_path):
    (tmp_path / "good.md").write_text("old")
    report = tr.Report({"good": age(), "bad": wrong(), "worse": wrong("Worse")})
    with pytest.raises(tr.ReportError) as error:
        report.save(tmp_path / "{name}.md", tmp_path / "all.md")
    said = str(error.value)
    assert said.startswith("2 of 3 tables fail, so no file is written:")
    assert "\n- bad: cells(): there is no row 'Mode'" in said
    assert "\n- worse: " in said and "good" not in said
    assert files(tmp_path) == ["good.md"]
    assert (tmp_path / "good.md").read_text() == "old"


def test_what_fails_on_the_page_is_listed_too(tmp_path):
    report = tr.Report({"a": age(), "b": too_high(), "c": too_high()})
    with pytest.raises(tr.ReportError, match=r"(?s)2 of 3 .*- b: .*- c: "):
        report.save(tmp_path / "{name}.pdf", tmp_path / "{name}.docx")
    assert files(tmp_path) == []


def test_a_table_that_cannot_be_calculated_stands_in_the_same_list():
    class Broken:
        def __tabreport__(self):
            raise KeyError("AGE")

    given = {"a": Broken(), "b": age(), "c": wrong(), "d": Broken()}
    with pytest.raises(tr.ReportError) as error:
        tr.Report(given)
    said = str(error.value)
    assert said.startswith("3 of 4 tables fail")
    assert "- a: KeyError: 'AGE'" in said
    assert said.index("- a:") < said.index("- c: cells()") < said.index("- d:")


def test_a_full_disk_changes_no_file(tmp_path, monkeypatch):
    (tmp_path / "a.md").write_text("old")
    real, calls = os.fdopen, []

    def full(handle, mode):
        calls.append(handle)
        if len(calls) == 2:
            os.close(handle)
            raise OSError(28, "No space left on device")
        return real(handle, mode)

    monkeypatch.setattr(os, "fdopen", full)
    with pytest.raises(tr.ReportError, match=r"Not saved.*b\.md.*Saved: none"):
        tr.Report({"a": age(), "b": sex()}).save(tmp_path / "{name}.md")
    assert files(tmp_path) == ["a.md"]
    assert (tmp_path / "a.md").read_text() == "old"


# ---- wrong names ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("given", "message"),
    [
        ({}, "the dictionary is empty"),
        ({"a": [1, 2], "b": [3, 4]}, r"columns.*pandas\.DataFrame"),
        ({"a": 1}, r"columns.*pandas\.DataFrame"),
        ({1: AGE}, "1 is not a name"),
        ({"a/b": AGE}, "'a/b'.*file"),
        ({" ": AGE}, "' '.*file"),
        ({"T_1": AGE, "t_1": AGE}, "'T_1' and 't_1'"),
    ],
)
def test_wrong_names(given, message):
    with pytest.raises(tr.ReportError, match=message):
        tr.Report(given)


def test_name_without_names_says_how_to_give_them(tmp_path):
    with pytest.raises(tr.ReportError, match=r'tr\.Report\(\{"t_14_1_1": table'):
        age().save(tmp_path / "{name}.pdf")
    # A page column of this name is the one of the user.
    data = pd.DataFrame({"name": ["Ann", "Bo"], "x": ["1", "2"]})
    tr.Report(data, pages="name").save(tmp_path / "{name}.md")
    assert files(tmp_path) == ["Ann.md", "Bo.md"]


def test_a_dictionary_is_no_part_of_a_page():
    with pytest.raises(tr.ReportError, match="cannot stand inside a page"):
        tr.one_page([{"a": AGE}, AGE])
    assert texts(tr.Report({"a": AGE}))[0] == ["n", "90"]


def test_steps_and_pages_that_fail_stand_in_one_list(tmp_path):
    report = tr.Report({"a": age(), "b": wrong(), "c": too_high()})
    with pytest.raises(tr.ReportError, match=r"(?s)2 of 3 .*- b: .*- c: "):
        report.save(tmp_path / "{name}.pdf")
    # A screen has no page that can be too small.
    with pytest.raises(tr.ReportError, match=r"(?s)1 of 3 .*- b: "):
        report.save(tmp_path / "{name}.html")


def test_the_error_can_come_from_another_process():
    with pytest.raises(tr.ReportError) as error:
        tr.Report({"a": wrong()}).save("a.pdf")
    again = pickle.loads(pickle.dumps(error.value))
    assert isinstance(again, tr.ReportError) and str(again) == str(error.value)
    assert str(again).startswith("1 of 1 table fails")
