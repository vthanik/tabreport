"""One theme for the tables of a whole study: what it skips, and what it may say."""

import pandas as pd
import pytest
from seen import Told, texts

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
