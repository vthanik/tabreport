"""A printed text never stands on the numbers of something else."""

import pandas as pd
import pytest
from seen import texts
from test_told import Told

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
    with pytest.raises(
        tr.ReportError, match="'Week 2' is the name of another row group"
    ):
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


def test_the_text_above_the_row_labels_may_be_the_name_of_a_column():
    """No numbers stand below it, so nobody can read them as those of another one."""
    made = report().row_labels(header="Active")
    assert str(made).count("Active") == 2


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("Active\n10 mg", "Placebo\n0 mg"),
        ("Active (N=5)", "Placebo (N=6)"),
        ("Active (N={n})", "Placebo"),
        ("ACTIVE", "PLACEBO"),
        ("Active ", " Placebo"),
        (tr.markdown("**Active**"), tr.markdown("**Placebo**")),
        ("active\n10 mg", "Drug"),
    ],
)
def test_a_name_with_something_beside_it_is_still_that_name(one, other):
    made = report().column_headers({"Placebo": one, "Active": other})
    with pytest.raises(tr.ReportError, match="'Active' is the name of another column"):
        str(made)
    rows = pd.DataFrame({"arm": ["Placebo", "Active"], "n": ["1", "2"]})
    made = tr.Report(rows, row_labels="arm")
    with pytest.raises(tr.ReportError, match="'Active' is the name of another row"):
        str(made.replace_text({"Placebo": one, "Active": other}))


def test_a_name_with_something_beside_it_is_fine_if_the_name_itself_stays():
    words = {"Placebo": "Active\n10 mg", "Active": "Active\n20 mg"}
    assert str(report().column_headers(words)).count("Active") == 2


def test_columns_with_a_space_at_the_end_are_the_same():
    with pytest.raises(tr.ReportError, match="would both print as 'Drug'"):
        str(report().column_headers({"Placebo": "Drug", "Active": "Drug "}))


def test_headers_may_be_empty():
    assert "Male" in str(report().column_headers({"Placebo": "", "Active": ""}))


def test_names_from_a_merge_may_stand_below_their_headers():
    data = pd.DataFrame({"row": ["a"], "n": ["1"], "n_trt": ["2"]})
    over = {"Placebo": {"n": "n"}, "Active": {"n_trt": "n"}}
    assert str(tr.Report(data, row_labels="row").column_headers(over)).count(" n") == 2
    swap = {"Placebo": {"n": "n_trt"}, "Active": {"n_trt": "n"}}
    with pytest.raises(tr.ReportError, match="is the name of another column"):
        str(tr.Report(data, row_labels="row").column_headers(swap))


def two_arms(labels):
    """A table of another package, with its own headers, and one more step."""
    data = pd.DataFrame({"p1": ["1"], "p2": ["2"], "a1": ["3"], "a2": ["4"]})
    own = {"Placebo": {"p1": "n", "p2": "%"}, "Active": {"a1": "n", "a2": "%"}}
    steps = [("column_headers", (own,), {})]
    return str(tr.Report(Told(data, own_steps=steps)).column_headers(labels))


def test_headers_below_one_treatment_cannot_swap():
    """The header of the same name below the other treatment is no excuse."""
    with pytest.raises(tr.ReportError, match="'%' is the name of another column"):
        two_arms({"p1": "%", "p2": "n"})


def test_capitals_alone_are_no_other_name():
    assert "Subjects" in two_arms({"p1": "N", "a1": "Subjects"})


def test_an_empty_header_is_no_name():
    steps = [("column_headers", ({"Placebo": "", "Active": "Drug"},), {})]
    made = tr.Report(Told(FRAME, row_labels="row", own_steps=steps))
    made = made.column_headers({"Placebo": "Control", "Active": ""})
    assert "Control" in str(made)


def test_a_cell_step_cannot_give_a_row_the_name_of_another_one():
    with pytest.raises(tr.ReportError, match="would both print as 'Female'"):
        str(report().cells(rows="Male", columns="row", text="Female"))


CLASSES = pd.DataFrame(
    {
        "term": ["Nervous system", "Headache", "Skin", "Rash"],
        "deep": [0, 1, 0, 1],
        "n": ["8", "7", "5", "3"],
    }
)


def test_a_text_for_a_row_leaves_its_name():
    assert texts(report().cells(rows="Male", text="-"))[0] == ["Male", "-", "-"]
    assert texts(tr.Report(FRAME).cells(rows="Male", text="-"))[0] == ["-", "-", "-"]


def test_rows_below_different_rows_cannot_swap():
    made = tr.Report(CLASSES, row_labels="term", indent="deep")
    with pytest.raises(tr.ReportError, match="'Rash' is the name of another row"):
        str(made.replace_text({"Headache": "Rash", "Rash": "Headache"}))


def test_the_values_of_a_list_cannot_swap():
    data = pd.DataFrame({"id": ["01", "02", "03"], "sex": ["M", "F", "U"]})
    for made in (tr.Report(data), tr.Report(data, row_labels="id")):
        with pytest.raises(tr.ReportError, match="'M' and 'F' would change places"):
            str(made.replace_text({"M": "F", "F": "M"}))
        both = made.replace_text({"U": "Unknown", "M": "Male", "F": "Female"})
        assert "Unknown" in str(both)
        assert str(made.replace_text({"U": "F"})).count("F") == 2


def test_notes_may_change_places():
    made = report().add_footnote("One.").add_footnote("Two.")
    assert "Two.\nOne." in str(made.replace_text({"One.": "Two.", "Two.": "One."}))


def test_an_empty_list_has_no_names():
    made = tr.Report(FRAME.iloc[:0], row_labels="row").no_data("Nobody.")
    assert "Nobody." in str(made.column_headers({"Placebo": "Drug"}))


def test_the_message_names_both_texts():
    with pytest.raises(tr.ReportError, match=r"^'Male' and 'Female' would both"):
        str(report().replace_text({"Male": "Person", "Female": "Person"}))
    pages = tr.Report(FRAME.assign(arm=["A", "B"]), row_labels="row", pages="arm")
    with pytest.raises(tr.ReportError, match="'B' is the name of another page"):
        str(pages.replace_text({"A": "B", "B": "A"}))
