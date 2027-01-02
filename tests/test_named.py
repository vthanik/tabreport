"""A dictionary of tables: a file for each name, one for all, and none if one fails."""

import datetime as dt
import io
import os
import pickle
import re
import traceback
from itertools import count
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from matplotlib.figure import Figure
from seen import Told, notes, pages, texts

import tabreport as tr
from tabreport import _bands
from tabreport._ready import Ready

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


def three(folder):
    """Two old files and a new one, and how to save them."""
    for name in ("a.md", "c.md"):
        (folder / name).write_text("old")
    (folder / "a.md").chmod(0o640)
    report = tr.Report({"a": age(), "b": sex(), "c": age()})
    return lambda *more: report.save(folder / "{name}.md", *more)


def as_before(folder):
    assert files(folder) == ["a.md", "c.md"]
    assert [(folder / one).read_text() for one in files(folder)] == ["old", "old"]


def fails(monkeypatch, where, name, at, error):
    """Let the calls of a function fail that are counted in ``at``."""
    real, calls = getattr(where, name), []

    def some(*args, **words):
        calls.append(args)
        if len(calls) in at:
            raise error
        return real(*args, **words)

    monkeypatch.setattr(where, name, some)


DENIED = PermissionError(13, "Permission denied")


def test_a_full_disk_changes_no_file(tmp_path, monkeypatch):
    save = three(tmp_path)
    fails(monkeypatch, Path, "open", [2], OSError(28, "No space left on device"))
    with pytest.raises(tr.ReportError, match=r"Not saved.*b\.md.*No file was changed"):
        save()
    as_before(tmp_path)


@pytest.mark.parametrize("at", [1, 2, 3, 4, 5])
def test_a_file_that_is_open_elsewhere_changes_no_file(tmp_path, monkeypatch, at):
    save = three(tmp_path)
    fails(monkeypatch, os, "replace", [at], DENIED)
    name = "aabcc"[at - 1]
    with pytest.raises(tr.ReportError, match=rf"Not saved.*{name}\.md \(Permission"):
        save()
    as_before(tmp_path)


@pytest.mark.parametrize("at", [1, 2, 3, 4, 5])
def test_an_interrupt_changes_no_file(tmp_path, monkeypatch, at):
    save = three(tmp_path)
    fails(monkeypatch, os, "replace", [at], KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        save()
    as_before(tmp_path)


def test_a_stream_that_fails_changes_no_file(tmp_path):
    save, closed = three(tmp_path), io.BytesIO()
    closed.close()
    page = tr.Report({"a": age(), "b": sex(), "c": age()})
    with pytest.raises(ValueError, match="closed file"):
        page.save(tmp_path / "{name}.md", closed, format="md")
    as_before(tmp_path)
    save()
    assert files(tmp_path) == ["a.md", "b.md", "c.md"]
    assert (tmp_path / "a.md").stat().st_mode & 0o777 == 0o640


@pytest.mark.parametrize("error", [DENIED, KeyboardInterrupt()])
def test_a_file_that_cannot_be_put_back_is_named(tmp_path, monkeypatch, error):
    save = three(tmp_path)
    # c.md cannot be replaced, and then a.md cannot be put back.
    fails(monkeypatch, os, "replace", [4, 5], error)
    if isinstance(error, KeyboardInterrupt):
        fails(monkeypatch, os, "replace", [5], DENIED)
    with pytest.raises((tr.ReportError, KeyboardInterrupt)) as caught:
        save()
    said = "".join(traceback.format_exception_only(caught.value))
    (kept,) = (one for one in files(tmp_path) if one.startswith(".tr-"))
    assert re.search(rf"Not put back: .*a\.md \(the old file is .*{kept}\)", said)
    assert (tmp_path / kept).read_text() == "old"
    assert files(tmp_path)[1:] == ["a.md", "c.md"]


# ---- wrong names ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("given", "message"),
    [
        ({}, "the dictionary is empty"),
        ({"a": [1, 2], "b": [3, 4]}, r"columns.*pandas\.DataFrame"),
        ({"a": 1}, r"columns.*pandas\.DataFrame"),
        ({"stat": ["n", "Mean"], "drug": ["90", "63.3"]}, r"columns.*pandas\.DataF"),
        ({"stat": ["", "x" * 9999]}, r"columns.*pandas\.DataFrame"),
        ({"a": ["no.png", "b.PNG"]}, r"cannot read 'no\.png'"),
        ({1: AGE}, "1 is not a name"),
        ({"a/b": AGE}, "'a/b'.*file"),
        ({" ": AGE}, "' '.*file"),
        ({"T_1": AGE, "t_1": AGE}, "'T_1' and 't_1'"),
        ({"t_1": AGE, "T_1": AGE}, "'t_1' and 'T_1'.*Write another name"),
        ({"a/b": AGE}, "Write another name, such as 'a_b'"),
        ({"CON": AGE}, "Windows.*such as 'CON_1'"),
        ({"lpt1.x": AGE}, r"Windows.*such as 'lpt1_1\.x'"),
        ({"a\x07b": AGE}, "such as 'a_b'"),
    ],
)
def test_wrong_names(given, message):
    with pytest.raises(tr.ReportError, match=message):
        tr.Report(given)


@pytest.mark.parametrize(
    ("names", "said"),
    [
        (("{name}.md", "ALL.md"), r"'.*all\.md' and '.*ALL\.md'.*Change one"),
        (("T.rtf", "{name}.md", "t.rtf"), r"T\.rtf' and '.*t\.rtf'"),
        (("CON.md",), r"'CON\.md'.*Windows.*such as 'CON_1\.md'"),
        (("a?.md",), r"'a\?\.md'.*such as 'a_\.md'"),
    ],
)
def test_names_that_are_wrong_stop_first(tmp_path, monkeypatch, names, said):
    calls = []
    monkeypatch.setattr(Ready, "whole", lambda *args, **words: calls.append(args))
    report = tr.Report({"all": age(), "b": sex()})
    with pytest.raises(tr.ReportError, match=said):
        report.save(*(tmp_path / one for one in names))
    assert files(tmp_path) == calls == []


def test_a_page_value_that_is_no_name_on_windows_stops(tmp_path):
    data = pd.DataFrame({"arm": ["AUX", "B"], "x": ["1", "2"]})
    report = tr.Report(data, pages="arm")
    with pytest.raises(tr.ReportError, match=r"'AUX\.md'.*Windows"):
        report.save(tmp_path / "{arm}.md")
    report.save(tmp_path / "t_{arm}.md")
    assert files(tmp_path) == ["t_AUX.md", "t_B.md"]


def test_the_printed_values_of_two_tables_are_not_one_file(tmp_path):
    report = tr.Report({"all-b": age(), "b": sex()})
    for name in ("all.rtf", "ALL.rtf"):  # Its second table is all-b.csv too.
        with pytest.raises(tr.ReportError, match=r"named twice.*-b\.csv"):
            report.save(tmp_path / "{name}.md", tmp_path / name, data=True)
    assert files(tmp_path) == []
    one = tr.Report({"all": age()})
    one.save(tmp_path / "{name}.md", tmp_path / "ALL.rtf", data=True)
    assert files(tmp_path) == ["ALL.rtf", "all.csv", "all.md"]


def test_all_files_of_one_save_have_the_same_time(tmp_path, monkeypatch):
    seconds = count()

    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return dt.datetime(2027, 1, 2, 3, 4, next(seconds), tzinfo=tz)

    monkeypatch.delenv("SOURCE_DATE_EPOCH", raising=False)
    clock = SimpleNamespace(datetime=Clock, UTC=dt.UTC)
    monkeypatch.setattr(_bands, "dt", clock)
    report = tr.Report({"a": age(), "b": sex()}).add_footnote("{datetime}")
    report.save(tmp_path / "{name}.md", tmp_path / "{name}.html")
    found = {re.search(r"02JAN2027 [\d:]+", f.read_text("utf-8"))[0]
             for f in tmp_path.iterdir()}  # fmt: skip
    assert len(found) == 1
    report.save(tmp_path / "a.md")
    (old,) = found
    assert old not in (tmp_path / "a.md").read_text("utf-8")


def test_a_table_without_the_page_column_is_named(tmp_path):
    report = tr.Report({"a": sex(), "b": age()})
    with pytest.raises(tr.ReportError, match=r"\{sex\}.*the table 'b' has no pages"):
        report.save(tmp_path / "{name}_{sex}.md")


def test_an_object_says_its_pages_where_it_is_made(tmp_path):
    """Its data are not in the hands of the user, so no ``tr.Report(data, ...)``."""

    table, figure = Told(data=AGE, row_labels="stat"), Told(data=Figure())
    for report in (tr.Report(table), tr.Report({"b": table})):
        with pytest.raises(tr.ReportError, match=r"Write pages='arm' in table\(\)"):
            report.save(tmp_path / "a_{arm}.md")
    with pytest.raises(tr.ReportError, match="pages='arm' where the figure is made"):
        tr.Report(figure).save(tmp_path / "a_{arm}.pdf")
    with pytest.raises(tr.ReportError, match=r"Write tr\.Report\(data, pages='arm'\)"):
        age().save(tmp_path / "a_{arm}.md")


def test_a_screen_says_nothing_of_files():
    report = tr.Report({"a": age(), "b": wrong()})
    with pytest.raises(tr.ReportError, match=r"1 of 2 tables fail:\n- b: cells"):
        repr(report)
    with pytest.raises(tr.ReportError, match=r"2 of 2 tables fail:\n- a: .*\n- b: "):
        tr.Report({"a": 1.5 + 2j, "b": wrong()})


def test_name_without_names_says_how_to_give_them(tmp_path):
    with pytest.raises(tr.ReportError, match=r'tr\.Report\(\{"t_14_1_1": table'):
        age().save(tmp_path / "{name}.pdf")
    # A page column of this name is the one of the user.
    data = pd.DataFrame({"name": ["Ann", "Bo"], "x": ["1", "2"]})
    tr.Report(data, pages="name").save(tmp_path / "{name}.md")
    assert files(tmp_path) == ["Ann.md", "Bo.md"]


def test_a_list_of_pictures_has_a_name_too(tmp_path):
    picture = tmp_path / "plot"  # Its name has no ending.
    figure = Figure()
    figure.savefig(picture, format="png")
    tr.Report({"a": [str(picture), picture]}).save(tmp_path / "{name}.html")
    assert files(tmp_path) == ["a.html", "plot"]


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


@pytest.mark.parametrize("data", ["v.txt", "{nme}.csv", 5, "no/v.csv"])
def test_a_wrong_data_stops_before_any_table_is_laid_out(tmp_path, monkeypatch, data):
    calls = []
    monkeypatch.setattr(Ready, "whole", lambda *args, **words: calls.append(args))
    data = tmp_path / data if isinstance(data, str) else data
    with pytest.raises(tr.ReportError, match=r"data= |nme|folder"):
        tr.Report({"a": age(), "b": sex()}).save(tmp_path / "{name}.md", data=data)
    assert calls == []


def test_each_table_is_laid_out_once_for_all_files(tmp_path, monkeypatch):
    real, calls = Ready.pages, []

    def pages_(self, *args, **words):
        calls.append(self.name)
        return real(self, *args, **words)

    monkeypatch.setattr(Ready, "pages", pages_)
    report = tr.Report({"a": age(), "b": sex()})
    names = ("{name}.pdf", "{name}.docx", "all.pdf", "all.docx")
    report.save(*(tmp_path / one for one in names))
    assert sorted(calls) == ["a", "b"]


class OddError(Exception):
    """An error of another package that pickle cannot make again."""

    def __init__(self, a, b):
        super().__init__(f"{a} and {b}")


class Breaks:
    def __tabreport__(self):
        raise OddError(1, 2)


def test_the_error_can_come_from_another_process(tmp_path):
    def save():
        tr.Report({"a": wrong(), "b": age()}).save(tmp_path / "a.pdf")

    for make in (save, lambda: tr.Report({"a": Breaks(), "b": wrong()})):
        with pytest.raises(tr.TablesError) as error:
            make()
        again = pickle.loads(pickle.dumps(error.value))
        assert isinstance(again, tr.TablesError) and str(again) == str(error.value)
        assert again.failed.keys() == error.value.failed.keys()
        assert str(again.failed["a"]) in str(again)
    assert "- a: OddError: 1 and 2" in str(again)


def test_the_error_of_another_package_keeps_its_cause(tmp_path):
    class Late:
        def __tabreport__(self, decimal_mark=None):
            if decimal_mark:
                raise KeyError("AGE")
            return {"data": AGE, "numbers": [{}, {}], "decimal_mark": "."}

    report = tr.Report({"a": Late(), "b": age()}).formats(decimal_mark=",")
    with pytest.raises(tr.TablesError) as error:
        report.save(tmp_path / "{name}.pdf")
    assert isinstance(error.value.__cause__, KeyError)
    assert isinstance(error.value.failed["a"], KeyError)
    report = tr.Report({"a": age(), "b": too_high()})
    with pytest.raises(tr.TablesError) as error:
        report.save(tmp_path / "{name}.pdf")
    assert "too high" in str(error.value.__cause__)
