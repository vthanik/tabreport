"""A printed text never stands on the numbers of something else."""

import pandas as pd
import pytest

import tabreport as tr

FRAME = pd.DataFrame(
    {"row": ["Male", "Female"], "Placebo": ["1", "2"], "Active": ["3", "4"]}
)


def report(**words):
    return tr.Report(FRAME, row_labels="row", **words)


SWAP = {"Placebo": "Active", "Active": "Placebo"}


@pytest.mark.parametrize("step", ["column_labels", "texts"])
def test_two_columns_cannot_swap_their_names(step):
    with pytest.raises(tr.ReportError, match="'Active' is the name of another column"):
        str(getattr(report(), step)(SWAP))


@pytest.mark.parametrize("step", ["column_labels", "texts"])
def test_a_column_cannot_take_the_name_of_another_one(step):
    with pytest.raises(tr.ReportError, match="'Placebo' would print as 'Active'"):
        str(getattr(report(), step)({"Placebo": "Active", "Active": "Drug"}))


def test_n_below_the_text_changes_nothing():
    with pytest.raises(tr.ReportError, match="is the name of another column"):
        str(
            report()
            .column_labels({"Placebo": "Active\n(N={n})", "Active": "Placebo"})
            .column_labels(n={"Placebo": 2, "Active": 2})
        )


def test_two_columns_cannot_print_the_same_header():
    with pytest.raises(tr.ReportError, match="would both print as 'Drug'"):
        str(report().column_labels({"Placebo": "Drug", "Active": "Drug"}))


def test_the_same_text_below_two_headers_is_fine():
    data = pd.DataFrame({"row": ["a"], "p1": ["1"], "p2": ["2"]})
    text = str(
        tr.Report(data, row_labels="row").column_labels(
            {"Placebo": {"p1": "n"}, "Active": {"p2": "n"}}
        )
    )
    assert text.count(" n") == 2


def test_a_header_over_others_cannot_take_the_name_of_another_column():
    data = FRAME.assign(High=["5", "6"])
    made = tr.Report(data, row_labels="row")
    over = {"Placebo": {"Active": "Low", "High": "High"}}
    with pytest.raises(tr.ReportError, match="'Placebo' is the name of another column"):
        str(made.column_labels({"row": "", "Placebo": "Control"}).column_labels(over))


def test_a_header_over_others_may_have_the_name_of_one_below_it():
    data = FRAME.assign(High=["5", "6"])
    over = {"Active": {"Active": "Low", "High": "High"}}
    assert "Low" in str(tr.Report(data, row_labels="row").column_labels(over))


def test_a_hidden_column_keeps_no_name():
    text = str(
        report()
        .cells(columns="Active", visible=False)
        .column_labels({"Placebo": "Active"})
    )
    assert "Active" in text


def test_two_rows_cannot_swap_their_names():
    with pytest.raises(tr.ReportError, match="'Female' is the name of another row"):
        str(report().texts({"Male": "Female", "Female": "Male"}))


def test_two_rows_cannot_get_the_same_text():
    with pytest.raises(tr.ReportError, match="would both print as 'Person'"):
        str(report().texts({"Male": "Person", "Female": "Person"}))


def test_the_same_row_in_two_sections_is_fine():
    data = pd.DataFrame(
        {
            "visit": ["Week 1", "Week 1", "Week 2"],
            "row": ["Male", "Female", "Other"],
            "n": ["1", "2", "3"],
        }
    )
    made = tr.Report(data, row_labels="row", sections="visit")
    assert "Male" in str(made.texts({"Other": "Male"}))
    with pytest.raises(tr.ReportError, match="'Week 2' is the name of another row"):
        str(made.texts({"Week 1": "Week 2", "Week 2": "Week 1"}))


def test_rows_below_different_rows_may_have_one_text():
    data = pd.DataFrame(
        {
            "row": ["Sex", "Missing", "Race", "Unknown"],
            "deep": [0, 1, 0, 1],
            "n": ["", "1", "", "2"],
        }
    )
    made = tr.Report(data, row_labels="row", indent="deep")
    assert str(made.texts({"Missing": "Unknown"})).count("Unknown") == 2


def test_a_list_with_the_same_name_in_many_rows_is_fine():
    data = pd.DataFrame({"id": ["1", "1", "2"], "event": ["Rash", "Rash", "Cough"]})
    text = str(tr.Report(data, row_labels="id").texts({"1": "Subject 1"}))
    assert text.count("Subject 1") >= 1
