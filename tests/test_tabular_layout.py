"""What an object says for ``layout="tabular"``, and the headers of a theme."""

import pandas as pd
import pytest

import tabreport as tr

DATA = pd.DataFrame(
    {
        "sex": ["F", "F", "M"],
        "what": ["", "Age", "Age"],
        "stat": ["", "Mean", "Mean"],
        "drug": ["", "62.5", "75.5"],
        "placebo": ["", "67.0", "64.5"],
    }
)


class Told:
    """A table that says by itself what its columns are for."""

    def __init__(self, data=DATA, **words):
        self.words = {
            "data": data,
            "row_labels": "stat",
            "row_groups": ["sex", "what"],
            "columns": ["drug", "placebo"],
            "layout": "tabular",
            **words,
        }

    def __tabreport__(self):
        return self.words


def lines(made):
    return [line.split() for line in repr(made).splitlines()]


def header(made):
    """The texts of the last header row, from the left."""
    return [cell.plain for cell in made._ready()[0].pages()[0].header[-1].cells]


def test_the_header_of_the_row_labels_heads_the_column_that_the_object_names():
    made = tr.Report(Told(header_over="what")).row_labels(header="Characteristic")
    assert header(made) == ["sex", "Characteristic", "", "drug", "placebo"]
    plain = tr.Report(Told()).row_labels(header="Characteristic")
    assert header(plain) == ["sex", "what", "Characteristic", "drug", "placebo"]


def test_a_list_gives_each_of_these_columns_its_header():
    table = tr.Report(Told(header_over="what"))
    made = table.row_labels(header=["Variable", "Statistic"])
    assert header(made) == ["sex", "Variable", "Statistic", "drug", "placebo"]
    with pytest.raises(tr.ReportError, match=r"has 3 texts, .* have 2 column"):
        repr(table.row_labels(header=["a", "b", "c"]))
    with pytest.raises(tr.ReportError, match=r"has 2 texts, .* have 1 column"):
        repr(tr.Report(Told()).row_labels(header=["a", "b"]))
    with pytest.raises(
        tr.ReportError, match=r"row_labels\(header=\['Variable', 'x'\]\)"
    ):
        repr(made.replace_text({"Statistic": "x"}))


def test_one_text_leaves_the_other_columns_without_one():
    words = {"row_groups": ["sex", "what", "more"], "header_over": "what"}
    table = tr.Report(Told(DATA.assign(more="x"), **words))
    assert header(table)[:4] == ["sex", "what", "more", ""]
    assert header(table.row_labels(header="All"))[:4] == ["sex", "All", "", ""]
    three = table.row_labels(header=["a", "b", "c"])
    assert header(three)[:4] == ["sex", "a", "b", "c"]
    with pytest.raises(tr.ReportError, match=r"header= takes text, not \[\]"):
        table.row_labels(header=[])


def test_header_over_names_a_row_group():
    with pytest.raises(tr.ReportError, match="header_over names 'drug'"):
        repr(tr.Report(Told(header_over="drug")))


def test_a_line_that_holds_only_n_goes_with_it():
    n = {"drug": [2, None, None], "placebo": [3, None, None]}
    made = tr.Report(Told(row_n=n))
    assert ["F", "(N=2)", "(N=3)"] in lines(made)
    without = lines(made.row_groups(n=False))
    assert ["F"] not in without and ["F", "Age", "Mean", "62.5", "67.0"] in without


def test_an_empty_row_without_n_stays():
    data = pd.concat([DATA, DATA.iloc[:1].assign(sex="Nobody")])
    n = {"drug": [2, None, None, None], "placebo": [3, None, None, None]}
    made = tr.Report(Told(data, row_n=n)).row_groups(n=False)
    assert ["Nobody"] in lines(made) and ["F"] not in lines(made)


def test_the_rows_of_an_object_keep_their_order():
    """Two blocks of one name were brought together, so a row changed its place."""
    data = pd.DataFrame(
        {"what": ["Age", "Sex", "Age"], "stat": ["n", "F", "Mean"], "drug": "123"}
    ).assign(drug=["1", "2", "3"])
    made = tr.Report(
        Told(data, row_groups=["what"], columns=["drug"], layout="tabular")
    )
    found = [line[-1] for line in lines(made) if line and line[-1] in ("1", "2", "3")]
    assert found == ["1", "2", "3"]


OURS = tr.Theme().replace_text({"placebo": "PBO", "Active": "Verum", "F": "Women"})


def test_the_text_of_a_theme_is_for_headers_too():
    """A theme is for many tables, so it does not know their columns."""
    table = tr.Report(DATA, row_labels="stat", row_groups=["sex", "what"])
    made = table.theme(OURS)
    assert header(made)[-2:] == ["drug", "PBO"]
    assert ["Women"] in lines(made)
    both = made.column_headers({"Active": {"drug": "Drug", "placebo": "PBO"}})
    assert "Verum" in repr(both) and "Active" not in repr(both)
    lined = made.column_headers({"placebo": "placebo\n(N=5)"})
    assert header(lined)[-1] == "PBO\n(N=5)"
    whole = tr.Theme().replace_text({"placebo\n(N=5)": "PBO (5)"})
    lined = tr.Report(DATA, row_labels="stat").theme(whole)
    lined = lined.column_headers({"placebo": "placebo\n(N=5)"})
    assert header(lined)[-1] == "PBO (5)"


def test_a_column_is_found_by_the_text_of_the_theme_and_by_its_name():
    table = tr.Report(DATA, row_labels="stat", row_groups=["sex", "what"]).theme(OURS)
    for name in ("placebo", "PBO"):
        assert "here" in repr(table.cells(rows="Mean", columns=name, text="here"))


def test_the_text_of_the_table_still_has_to_name_the_header():
    table = tr.Report(DATA, row_labels="stat", row_groups=["sex", "what"]).theme(OURS)
    with pytest.raises(tr.ReportError, match=r"column_headers\(\{'placebo': 'P'\}\)"):
        repr(table.replace_text({"placebo": "P"}))


def test_a_theme_cannot_swap_two_columns():
    swap = tr.Theme().replace_text({"placebo": "drug", "drug": "placebo"})
    table = tr.Report(DATA, row_labels="stat", row_groups=["sex", "what"])
    with pytest.raises(tr.ReportError, match="is the name of another column"):
        repr(table.theme(swap))


ROWS = pd.DataFrame(
    {
        "what": ["Sex", "Sex", "Sex", "Age", "Age"],
        "stat": ["", "F", "M", "", "Mean"],
        "drug": ["", "3", "4", "", "62.5"],
        "p": ["0.40", "", "", "0.07", ""],
    }
)


def joined(**words):
    return tr.Report(
        Told(
            ROWS,
            row_groups=["what"],
            columns=["drug", "p"],
            header_over="what",
            joined_rows=[0, 3],
            **words,
        )
    )


def body(made):
    rows = made._ready()[0].pages()[0].body
    return [[c.plain.strip() for c in row.cells] for row in rows if row.kind == "body"]


def test_a_name_and_its_cells_stand_on_the_line_of_the_first_row_that_is_left():
    last = ["Age", "Mean", "62.5", "0.07"]
    second = ["", "M", "4", ""]
    assert body(joined()) == [["Sex", "F", "3", "0.40"], second, last]
    made = joined().cells(rows="F", visible=False)
    assert body(made) == [["Sex", "M", "4", "0.40"], last]
    made = joined().cells(rows=["F", "M"], visible=False)
    assert body(made) == [["Sex", "", "", "0.40"], last]
    made = joined().cells(rows={"stat": ""}, visible=False)
    assert body(made) == [["", "F", "3", ""], second, ["", "Mean", "62.5", ""]]


def test_the_numbers_of_a_name_line_up_with_those_of_the_other_rows():
    frame = ROWS.assign(p=["4.2 (0.5)", "", "9.5 (10.5)", "", ""])
    one = {"p": {"mean": 4.2, "sd": 0.5}}
    p = [one, {}, one, {}, {}]
    made = tr.Report(
        Told(
            frame,
            row_groups=["what"],
            columns=["drug", "p"],
            header_over="what",
            joined_rows=[0, 3],
            numbers=p,
        )
    )
    rows = [r for r in made._ready()[0].pages()[0].body if r.kind == "body"]
    ends = [len(r.cells[3].plain.rstrip()) for r in rows if r.cells[3].plain.strip()]
    assert len(ends) == 2 and ends[0] == ends[1]


def test_two_numbers_in_one_cell_keep_two_lines():
    made = joined().cells(rows="F", columns="p", text="NE")
    assert body(made)[:2] == [["Sex", "", "", "0.40"], ["", "F", "3", "NE"]]


def test_the_rows_that_join_another_must_be_rows():
    with pytest.raises(tr.ReportError, match="joined_rows holds numbers of rows"):
        repr(tr.Report(Told(joined_rows=[7])))


@pytest.mark.parametrize("old", ["what", "drug", "N", "Group", "stat"])
def test_the_call_that_a_message_proposes_does_it(old):
    """The step that a message writes changes every place with the old text."""
    frame = ROWS.rename(columns={"what": "what", "p": "placebo"})
    heads = {"Group": {"drug": "drug\nN", "placebo": "placebo\n  N"}}
    for layout in ("compact", "tabular"):
        made = tr.Report(frame, row_labels="stat", row_groups="what", layout=layout)
        made = made.column_headers(heads).row_labels(header="stat")
        if old == "what" and layout == "compact":  # It has no header there.
            with pytest.raises(tr.ReportError, match="no cell, name or note"):
                repr(made.replace_text({old: "New"}))
            continue
        with pytest.raises(tr.ReportError, match="prints in a header") as found:
            repr(made.replace_text({old: "New"}))
        call = str(found.value).partition("Write ")[2].rstrip(".")
        texts = repr(eval(f"made{call}", {"made": made}))
        assert "New" in texts, layout
        assert old not in [word for line in texts.splitlines() for word in line.split()]


def test_a_list_with_a_text_for_a_row_group_says_both_calls():
    made = tr.Report(Told(header_over="what"))
    with pytest.raises(tr.ReportError) as found:
        repr(made.row_labels(header=["Sex", "Variable", "Statistic"]))
    call = str(found.value).partition("Write ")[2].rstrip(".")
    assert header(eval(f"made{call}", {"made": made}))[:3] == [
        "Sex",
        "Variable",
        "Statistic",
    ]


def test_a_header_over_several_columns_cannot_take_the_name_of_one_with_n():
    made = tr.Report(DATA.drop(columns=["sex", "what"]), row_labels="stat")
    made = made.column_headers(n={"drug": 5, "placebo": 6})
    with pytest.raises(tr.ReportError, match="cannot be a header over several"):
        repr(made.column_headers({"drug": {"drug": "Low", "placebo": "High"}}))
