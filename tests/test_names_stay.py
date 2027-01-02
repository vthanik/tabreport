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


def test_two_columns_cannot_swap_their_names():
    with pytest.raises(tr.ReportError, match="'Active' is the name of another column"):
        str(report().column_headers(SWAP))


def test_a_column_cannot_take_the_name_of_another_one():
    with pytest.raises(tr.ReportError, match="'Placebo' would print as 'Active'"):
        str(report().column_headers({"Placebo": "Active", "Active": "Drug"}))


def test_n_below_the_text_changes_nothing():
    with pytest.raises(tr.ReportError, match="is the name of another column"):
        str(
            report()
            .column_headers({"Placebo": "Active\n(N={n})", "Active": "Placebo"})
            .column_headers(n={"Placebo": 2, "Active": 2})
        )


def test_two_columns_cannot_print_the_same_header():
    with pytest.raises(tr.ReportError, match="would both print as 'Drug'"):
        str(report().column_headers({"Placebo": "Drug", "Active": "Drug"}))


def test_the_same_text_below_two_headers_is_fine():
    data = pd.DataFrame({"row": ["a"], "p1": ["1"], "p2": ["2"]})
    text = str(
        tr.Report(data, row_labels="row").column_headers(
            {"Placebo": {"p1": "n"}, "Active": {"p2": "n"}}
        )
    )
    assert text.count(" n") == 2


def test_a_header_over_others_cannot_take_the_name_of_another_column():
    data = FRAME.assign(High=["5", "6"])
    made = tr.Report(data, row_labels="row")
    over = {"Placebo": {"Active": "Low", "High": "High"}}
    with pytest.raises(tr.ReportError, match="'Placebo' is the name of another column"):
        str(made.column_headers({"row": "", "Placebo": "Control"}).column_headers(over))


def test_a_header_over_others_may_have_the_name_of_one_below_it():
    data = FRAME.assign(High=["5", "6"])
    over = {"Active": {"Active": "Low", "High": "High"}}
    assert "Low" in str(
        tr.Report(data, row_labels="row", columns=["Active", "High"]).column_headers(
            over
        )
    )


def test_a_hidden_column_keeps_no_name():
    text = str(
        report()
        .cells(columns="Active", visible=False)
        .column_headers({"Placebo": "Active"})
    )
    assert "Active" in text


def test_two_rows_cannot_swap_their_names():
    with pytest.raises(tr.ReportError, match="'Female' is the name of another row"):
        str(report().replace_text({"Male": "Female", "Female": "Male"}))


def test_two_rows_cannot_get_the_same_text():
    with pytest.raises(tr.ReportError, match="would both print as 'Person'"):
        str(report().replace_text({"Male": "Person", "Female": "Person"}))


def test_the_same_row_in_two_sections_is_fine():
    data = pd.DataFrame(
        {
            "visit": ["Week 1", "Week 1", "Week 2"],
            "row": ["Male", "Female", "Other"],
            "n": ["1", "2", "3"],
        }
    )
    made = tr.Report(data, row_labels="row", row_groups="visit")
    assert "Male" in str(made.replace_text({"Other": "Male"}))
    with pytest.raises(tr.ReportError, match="'Week 2' is the name of another row"):
        str(made.replace_text({"Week 1": "Week 2", "Week 2": "Week 1"}))


def test_rows_below_different_rows_may_have_one_text():
    data = pd.DataFrame(
        {
            "row": ["Sex", "Missing", "Race", "Unknown"],
            "deep": [0, 1, 0, 1],
            "n": ["", "1", "", "2"],
        }
    )
    made = tr.Report(data, row_labels="row", indent="deep")
    assert str(made.replace_text({"Missing": "Unknown"})).count("Unknown") == 2


def test_a_list_with_the_same_name_in_many_rows_is_fine():
    data = pd.DataFrame({"id": ["1", "1", "2"], "event": ["Rash", "Rash", "Cough"]})
    text = str(tr.Report(data, row_labels="id").replace_text({"1": "Subject 1"}))
    assert text.count("Subject 1") >= 1
