"""Results of other packages, given to Report() and figure() as they are."""

import io

import matplotlib.pyplot as plt
import pandas as pd
import pytest
from great_tables import GT

import tabreport as tr

DATA = pd.DataFrame({"sex": ["F", "M"], "n": ["53", "33"], "p": ["61.6", "38.4"]})


class Result:
    """What another package has made."""

    def __init__(self, gives):
        self.gives = gives

    def __tabreport__(self):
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
    with pytest.raises(tr.ReportError, match=f"Result.*{message}"):
        tr.Report(Result((DATA, said)))


def finished():
    report = tr.Report(DATA, columns={"sex": "Sex", "n": "Number"})
    return report.title("Inner").footnote("A note.").style(columns="n", bold=True)


def test_a_page_for_each_value_of_a_column_that_the_result_does_not_have():
    """The table is made, so the way is one table for each value, in one file."""
    made = tr.Report(Result((DATA, {}))).title("Table 1")
    assert len(made.split_by("sex")._whole()) == 2
    with pytest.raises(tr.ReportError, match=r"value of 'PARAM'.*tr\.save\(\[") as e:
        made.split_by("PARAM")
    assert "The columns are" not in str(e.value)
    with pytest.raises(tr.ReportError, match="The columns are"):
        tr.Report(DATA).split_by("PARAM")


def test_a_result_that_gives_a_finished_report():
    inner = finished()
    for given in (inner, Result(inner), Result((inner, {}))):
        report = tr.Report(given)
        assert isinstance(report, tr.Report) and report is not inner
        assert report._says == inner._says and report.frame.equals(inner.frame)
    # The steps after it leave the first report as it was.
    more = tr.Report(Result(inner)).title("Outer").footnote("Two.")
    assert more._says.titles == ("Outer",) and more._says.notes == ("A note.", "Two.")
    assert inner._says.titles == ("Inner",) and inner._says.notes == ("A note.",)
    # A great_tables table inside, too.
    assert words(tr.Report(tr.Report(GT(DATA)))) == words(tr.Report(GT(DATA)))


def test_the_outer_words_win_over_those_of_the_report_inside():
    said = {"titles": ["Said"], "repeat_groups": "(c)", "columns": {"sex": "S"}}
    report = tr.Report(Result((finished(), said)))
    assert report._says.titles == ("Said",) and report._says.repeat_groups == "(c)"
    assert labels(report) == ["S"]
    # What it does not say stays.
    assert report._says.notes == ("A note.",)
    own = tr.Report(Result((finished(), said)), columns={"p": "Percent"})
    assert labels(own) == ["Percent"]
    with pytest.raises(tr.ReportError, match="'x'"):
        tr.Report(finished(), columns=["x"])
    with pytest.raises(tr.ReportError, match="comes from great_tables"):
        tr.Report(tr.Report(GT(DATA)), columns=["n"])


def test_results_go_into_one_file(plot, made):
    several = [Result(finished()), Result((DATA, {"titles": ["Two"]})), Result(plot)]
    several += [finished()]
    raw = io.BytesIO()
    tr.save(several, raw, format="html")
    page = raw.getvalue().decode()
    assert page.count("Inner") >= 2 and "Two" in page and page.count("<img") == 1
    with pytest.raises(tr.ReportError, match="a list of reports"):
        tr.save([DATA], raw, format="html")


def test_columns_are_not_for_a_great_tables_table():
    with pytest.raises(tr.ReportError, match="comes from great_tables"):
        tr.Report(Result((GT(DATA), {"columns": {"sex": "Sex"}})))


def test_other_objects_keep_their_errors():
    with pytest.raises(tr.ReportError, match=r"needs a data frame.*'object'"):
        tr.Report(object())
    with pytest.raises(tr.ReportError, match=r"needs a data frame.*'int'"):
        tr.Report(Result(5))
    with pytest.raises(tr.ReportError, match=r"needs a matplotlib.*'object'"):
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


def test_a_result_that_gives_a_finished_figure(plot, made):
    inner = tr.figure(plot, width=3, alt="Inner.").title("Figure 1")
    for given in (inner, Result(inner)):
        report = tr.figure(given)
        assert report is not inner and report._says.titles == ("Figure 1",)
        assert report._figure.width == 3 and report._figure.alt == "Inner."
        own = tr.figure(given, width=2, alt="Outer.", align="left")
        assert (own._figure.width, own._figure.alt) == (2, "Outer.")
        assert own._figure.align == "left" and inner._figure.align == "center"
    said = {"titles": ["Said"], "alt": "Said."}
    report = tr.figure(Result((inner, said)))
    assert report._says.titles == ("Said",) and report._figure.alt == "Said."
    assert b"<img" in made(tr.Report(Result(inner)), "html")
    with pytest.raises(tr.ReportError, match=r"needs a plot.*tr.Report"):
        tr.figure(Result(finished()))


@pytest.mark.parametrize(
    ("said", "message"),
    [
        ({"columns": {}}, "'columns'.*Known are"),
        ({"alt": 5}, "alt must be text"),
    ],
)
def test_wrong_settings_of_a_figure(plot, said, message):
    with pytest.raises(tr.ReportError, match=message):
        tr.figure(Result((plot, said)))


def page_words(report):
    return [
        ([t.text[0].text for t in one.titles], [n.text[0].text for n in one.notes])
        for one in report._whole()
    ]


def test_a_figure_in_a_list_keeps_its_notes(plot, made):
    said = {"titles": ["Figure 1"], "footnotes": ["A note."], "alt": "It goes up."}
    result = Result((plot, said))
    alone, listed = tr.figure(result), tr.figure([result])
    assert listed._says == alone._says and listed._says.notes == ("A note.",)
    assert listed._figure == alone._figure
    assert 'alt="It goes up."' in made(listed, "html").decode()


def test_the_last_note_of_a_figure_stays_the_last_one(plot):
    result = Result((plot, {"footnotes": ["A note."], "last_footnotes": ["CI, ..."]}))
    for report in (tr.figure(result), tr.figure([result])):
        report = report.footnote("Mine.").footnote("Source: x", position="first")
        words = [([], ["Source: x", "A note.", "Mine.", "CI, ..."])]
        assert page_words(report) == words


def test_each_figure_of_a_list_has_its_own_notes(plot, made):
    first = Result((plot, {"footnotes": ["One."], "alt": "First."}))
    second = Result(([plot, plot], {"titles": ["Two"], "footnotes": ["A.", "B."]}))
    report = tr.figure([first, second, plot])
    assert page_words(report) == [
        ([], ["One."]),
        *[(["Two"], ["A.", "B."])] * 2,
        ([], []),
    ]
    page = made(report, "html").decode()
    assert 'alt="First."' in page and 'alt="Two"' in page
    # What the user says is on every page. A title replaces those of the figures.
    report = report.title("All").footnote("For all.")
    assert page_words(report) == [
        (["All"], ["One.", "For all."]),
        *[(["All"], ["A.", "B.", "For all."])] * 2,
        (["All"], ["For all."]),
    ]
    for kind in ("rtf", "docx", "pdf"):
        assert made(report, kind)
    assert 'alt="Mine."' in made(tr.figure([first, plot], alt="Mine."), "html").decode()


def test_a_table_in_a_list_of_figures_is_an_error(plot):
    with pytest.raises(tr.ReportError, match="needs a matplotlib figure"):
        tr.figure([plot, Result(DATA)])


def test_a_figure_is_sent_to_the_right_function():
    with pytest.raises(tr.ReportError, match="is a figure"):
        tr.Report(Result((DATA, {"alt": "A curve"})))
