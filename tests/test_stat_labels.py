"""``.stat_labels()``: an object says which texts are names of statistics."""

from typing import Any

import pandas as pd
import pytest
from seen import texts

import tabreport as tr

USUAL = {"names": {}, "visible": True}


class Ages:
    """A table that can print the names of its statistics in other ways."""

    def __init__(self) -> None:
        self.asked: list[Any] = []

    def __tabreport__(self, stat_labels: Any = None) -> dict[str, Any]:
        self.asked.append(stat_labels)
        said = stat_labels or USUAL
        name = said["names"].get("mean", "Mean")
        rows = [f"Age, {name}" if said["visible"] else "Age"]
        data = {"row": rows, "drug": ["63.3"]}
        out: dict[str, Any] = {"row_labels": "row", "stat_labels": said}
        return {**out, "data": pd.DataFrame(data)}


def test_the_object_is_asked_for_other_names() -> None:
    ages = Ages()
    report = tr.Report(ages)
    assert texts(report) == [["Age, Mean", "63.3"]]
    assert texts(report.stat_labels(visible=False)) == [["Age", "63.3"]]
    named = report.stat_labels({"mean": "Average"})
    assert texts(named) == [["Age, Average", "63.3"]]
    assert ages.asked == [
        None,
        {"names": {}, "visible": False, "must": []},
        {"names": {"mean": "Average"}, "visible": True} | {"must": ["mean"]},
    ]


def test_the_last_step_wins_and_the_names_add_up() -> None:
    hidden = tr.Report(Ages()).stat_labels(visible=False)
    assert texts(hidden.stat_labels(visible=True)) == [["Age, Mean", "63.3"]]
    both = (
        tr.Report(Ages())
        .stat_labels({"mean": "Mean_"})
        .stat_labels({"mean": "Average"})
    )
    assert texts(both) == [["Age, Average", "63.3"]]


def test_in_a_theme_and_in_a_list() -> None:
    ours = tr.Theme().stat_labels(visible=False)
    plain = pd.DataFrame({"row": ["Age"], "drug": ["63.3"]})
    assert texts(tr.Report(Ages()).theme(ours)) == [["Age", "63.3"]]
    shown = tr.Report(Ages()).theme(ours).stat_labels(visible=True)
    assert texts(shown) == [["Age, Mean", "63.3"]]
    assert texts(tr.Report(plain).theme(ours)) == [["Age", "63.3"]]
    both = tr.Report([Ages(), plain]).stat_labels(visible=False)
    assert [str(one).count("Mean") for one in both._ready()] == [0, 0]
    assert texts(both) == [["Age", "63.3"]]


def test_a_theme_of_a_figure_skips_it(plot: Any) -> None:
    ours = tr.Theme().stat_labels(visible=False)
    assert tr.Report(plot).theme(ours)._ready()
    with pytest.raises(tr.ReportError, match="is for a table, and this is a figure"):
        tr.Report(plot).stat_labels(visible=False)._ready()


@pytest.mark.parametrize(
    ("words", "message"),
    [
        (((), {}), "says nothing"),
        ((("column",), {}), "in a dictionary"),
        ((({},), {}), "empty"),
        ((({"n (%)": ""},), {}), r"visible=False"),
        ((({"n (%)": 1},), {}), "text"),
        (((), {"visible": "AGE"}), "True or False"),
        (((), {"stats": False}), "there is no stats="),
    ],
)
def test_likely_mistakes_stop(words: Any, message: str) -> None:
    args, said = words
    with pytest.raises(tr.ReportError, match=message):
        tr.Report(Ages()).stat_labels(*args, **said)


def test_a_data_frame_does_not_know_its_statistics() -> None:
    plain = tr.Report(pd.DataFrame({"row": ["Mean"], "drug": ["63.3"]}))
    with pytest.raises(tr.ReportError, match=r'\.replace_text\(\{"Mean \(SD\)"'):
        str(plain.stat_labels(visible=False))
