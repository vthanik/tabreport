"""Results of other packages, given to Report() and figure() as they are."""

import matplotlib.pyplot as plt
import pandas as pd
import pytest
from great_tables import GT

import tabular_report as tr

DATA = pd.DataFrame({"sex": ["F", "M"], "n": ["53", "33"], "p": ["61.6", "38.4"]})


class Result:
    """What another package has made."""

    def __init__(self, gives):
        self.gives = gives

    def __tabular_report__(self):
        return self.gives


def words(report):
    return [[c.plain for c in row.cells] for row in report._whole()[0].body]


def labels(report):
    return [c.plain for c in report._whole()[0].header[-1].cells]


@pytest.mark.parametrize("gives", [DATA, (DATA, {})])
def test_a_result_with_a_data_frame(gives):
    report = tr.Report(Result(gives))
    assert words(report) == [["F", "53", "61.6"], ["M", "33", "38.4"]]
    assert labels(tr.Report(Result(gives), columns={"sex": "Sex"})) == ["Sex"]


def test_a_result_with_a_great_tables_table():
    report = tr.Report(
        Result((GT(DATA), {"titles": ["Table 1", "Sex"], "footnotes": ["A note."]}))
    )
    assert report._says.titles == ("Table 1", "Sex")
    assert words(report) == [["F", "53", "61.6"], ["M", "33", "38.4"], ["A note."]]
    assert "Table 1" in repr(report)


def test_settings_of_a_result_are_the_first_steps():
    said = {
        "titles": ["Table 1"],
        "footnotes": ["One."],
        "keep_together": True,
        "columns": {"sex": "Sex", "n": "Number"},
    }
    report = tr.Report(Result((DATA, said)))
    assert report._says.columns == (("sex", "Sex"), ("n", "Number"))
    assert labels(report.groups("sex")) == ["Number"]
    assert report._says.keep_together is True
    more = report.title("Table 2").footnote("Two.").page(keep_together=False)
    assert more._says.titles == ("Table 2",)
    assert more._says.notes == ("One.", "Two.")
    assert more._says.keep_together == ()
    # What the user says wins.
    own = tr.Report(Result((DATA, said)), columns=["sex", "p"])
    assert labels(own.groups("sex")) == ["p"]
    kept = report.groups("sex")._whole()[0].body
    assert [row.kind for row in kept] == ["group", "body", "blank", "group", "body"]


@pytest.mark.parametrize(
    ("said", "message"),
    [
        ({"title": ["Table 1"]}, "'title'.*Known are"),
        ({"titles": "Table 1"}, "titles must be a list"),
        ({"titles": [1]}, "titles must be a list"),
        ({"footnotes": "One."}, "footnotes must be a list"),
        ({"keep_together": "soc"}, "keep_together must be True or False"),
        ({"columns": ["sex"]}, "columns must be a dictionary"),
    ],
)
def test_wrong_settings_name_the_result(said, message):
    with pytest.raises(tr.TabularReportError, match=f"Result.*{message}"):
        tr.Report(Result((DATA, said)))


def test_columns_are_not_for_a_great_tables_table():
    with pytest.raises(tr.TabularReportError, match="comes from great_tables"):
        tr.Report(Result((GT(DATA), {"columns": {"sex": "Sex"}})))


def test_other_objects_keep_their_errors():
    with pytest.raises(tr.TabularReportError, match=r"needs a data frame.*'object'"):
        tr.Report(object())
    with pytest.raises(tr.TabularReportError, match=r"needs a data frame.*'int'"):
        tr.Report(Result(5))
    with pytest.raises(tr.TabularReportError, match=r"needs a matplotlib.*'object'"):
        tr.figure(object())


@pytest.fixture
def plot():
    figure, axes = plt.subplots(figsize=(4, 2))
    axes.plot([1, 2])
    yield figure
    plt.close(figure)


def test_a_result_with_a_figure(plot, made):
    assert len(tr.figure(Result(plot))._figure.plots) == 1
    # Two plots are not a plot with settings.
    for two in ([plot, plot], (plot, plot)):
        assert len(tr.figure(Result(two))._figure.plots) == 2
    said = {"titles": ["Figure 1"], "footnotes": ["A note."], "alt": "It goes up."}
    report = tr.figure(Result(([plot], said)))
    assert report._says.titles == ("Figure 1",)
    assert report._says.notes == ("A note.",)
    assert 'alt="It goes up."' in made(report, "html").decode()
    own = tr.figure(Result((plot, said)), alt="Mine.").title("Figure 2")
    assert 'alt="Mine."' in made(own, "html").decode()
    assert own._says.titles == ("Figure 2",)


@pytest.mark.parametrize(
    ("said", "message"),
    [
        ({"columns": {}}, "'columns'.*Known are"),
        ({"alt": 5}, "alt must be text"),
    ],
)
def test_wrong_settings_of_a_figure(plot, said, message):
    with pytest.raises(tr.TabularReportError, match=message):
        tr.figure(Result((plot, said)))
