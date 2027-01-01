"""One theme for the tables of a whole study: what it skips, and what it may say."""

import sys

import pandas as pd
import pytest
from great_tables import GT
from seen import Told, notes, texts

import tabreport as tr

MEANS = pd.DataFrame({"stat": ["Mean (SD)"], "drug": ["63.3 (9.1)"]})
COUNTS = pd.DataFrame({"stat": ["Women"], "drug": ["53 (61.6)"]})
BEHIND = {
    "mean": [{"drug": {"mean": 63.34, "sd": 9.12}}],
    "n": [{"drug": {"n": 53, "percent": 61.63}}],
}


def means():
    return tr.Report(Told(MEANS, row_labels="stat", numbers=BEHIND["mean"]))


def counts():
    return tr.Report(Told(COUNTS, row_labels="stat", numbers=BEHIND["n"]))


def first(report):
    return texts(report)[0][1]


# ---- what a table does not have ------------------------------------------------


def test_a_theme_skips_a_statistic_that_a_table_does_not_have():
    ours = tr.Theme().precision(mean=".2f", sd=".3f", percent=".0f")
    assert first(means().theme(ours)) == "63.34 (9.120)"
    assert first(counts().theme(ours)) == "53 (62)"
    assert first(tr.Report(COUNTS).theme(ours)) == "53 (61.6)"
    assert first(tr.Report([counts()]).theme(ours)) == "53 (62)"


def test_a_theme_skips_decimals_without_a_column_of_numbers():
    ours = tr.Theme().precision(".1f")
    assert first(counts().theme(ours)) == "53 (61.6)"
    numbers = pd.DataFrame({"stat": ["a"], "drug": [1.25]})
    assert first(tr.Report(numbers, row_labels="stat").theme(ours)) == "1.3"


def test_a_theme_skips_a_text_that_a_table_does_not_have():
    ours = tr.Theme().texts({"Women": "Female", "Men": "Male"})
    assert texts(counts().theme(ours))[0][0] == "Female"
    assert texts(means().theme(ours))[0][0] == "Mean (SD)"


@pytest.mark.parametrize("name", ["maen", "Mean", "mean_"])
def test_a_misspelled_statistic_stops_where_the_table_shows_it(name):
    ours = tr.Theme().precision(**{name: ".2f"})
    with pytest.raises(tr.ReportError, match=f"'{name.strip('_')}.*'mean'"):
        first(means().theme(ours))


def test_a_step_of_the_table_itself_still_stops():
    with pytest.raises(tr.ReportError, match="no cell has the statistic 'mean'"):
        first(counts().precision(mean=".2f"))
    with pytest.raises(tr.ReportError, match="no column of numbers"):
        first(counts().precision(".1f"))
    with pytest.raises(tr.ReportError, match="no cell, label or note is 'Men'"):
        first(counts().texts({"Men": "Male"}))


# ---- footnotes of all tables ---------------------------------------------------


@pytest.fixture
def one_time(monkeypatch):
    """The name of the program, and 2 January 2027, 03:04:05 in UTC."""
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1798859045")
    main = type(sys)("__main__")
    main.__file__ = "/study/t_ae.py"
    monkeypatch.setitem(sys.modules, "__main__", main)


TIME = "02JAN2027 03:04:05"
SOURCE = "Source: ADAE. {program}, {datetime}"
PRINTED = f"Source: ADAE. t_ae.py, {TIME}"


def test_a_theme_has_a_footnote_for_all_tables(one_time):
    ours = tr.Theme().add_footnote(SOURCE)
    report = means().theme(ours).add_footnote("Safety population.")
    report = report.add_footnote({"SD": "standard deviation"})
    report = report.add_footnote("At the first visit.", columns="drug")
    want = [
        "Safety population.",
        "a At the first visit.",
        "Abbreviation: SD, standard deviation.",
        PRINTED,
    ]
    assert notes(report) == want
    assert notes(counts().theme(ours)) == [PRINTED]
    assert notes(tr.Report([counts()]).theme(ours)) == [PRINTED]
    # A table can leave it out, or write another one.
    assert notes(counts().theme(ours).texts({SOURCE: ""})) == []
    assert notes(counts().theme(ours).texts({SOURCE: "ADSL"})) == ["ADSL"]
    assert notes(counts().theme(ours).add_footnote(visible=False)) == []


def test_program_and_datetime_stand_in_every_footnote(one_time, plot, made):
    words = tr.markdown("*Made by* {program}, {datetime}")
    want = f"Made by t_ae.py, {TIME}"
    assert notes(counts().add_footnote(words)) == [want]
    marked = counts().add_footnote("{program_path}", rows="Women")
    assert notes(marked) == ["a /study/t_ae.py"]
    for given in (GT(COUNTS), plot):
        text = made(tr.Report(given).add_footnote("{program}, {datetime}"), "html")
        assert f"t_ae.py, {TIME}" in text.decode()
    assert f"t_ae.py, {TIME}" in counts().add_footnote(words).to_gt().as_raw_html()
    # A page column with such a name is the one of the user.
    data = COUNTS.assign(program="A")
    own = tr.Report(data, pages="program").add_footnote("Program {program}")
    assert notes(own) == ["Program A"]


def test_the_footnote_of_a_theme_stands_once_on_a_page_with_parts(one_time, plot):
    ours = tr.Theme().add_footnote(SOURCE)
    own = means().theme(ours).add_footnote({"SD": "standard deviation"})
    page = tr.one_page([own, [counts(), plot]]).theme(ours).add_footnote("Of the page.")
    want = ["Of the page.", "Abbreviation: SD, standard deviation.", PRINTED]
    assert notes(page) == want


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda t: t.add_footnote("For {SEX}."), r"'\{SEX\}'.*\{program\}"),
        (lambda t: t.add_footnote("{progam}"), r"'\{progam\}'.*\{program\}"),
        (lambda t: t.add_footnote("One.", rows="Women"), "belong to one table"),
        (lambda t: t.add_footnote("One.", columns="drug"), "belong to one table"),
    ],
)
def test_a_footnote_of_a_theme_names_nothing_of_one_table(make, message):
    with pytest.raises(tr.ReportError, match=message):
        make(tr.Theme())
