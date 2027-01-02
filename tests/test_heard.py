"""HTML and Word say which header belongs to which number, for people who hear it."""

import math
import re
import subprocess
import sys
import zipfile

import pandas as pd
import pytest
from great_tables import GT
from heard import heard

import tabreport as tr
from tabreport._formats.docx import fragment as embedded
from tabreport._formats.html import fragment

# Two visits, two variables, two statistics. Every number stands there once.
DATA = pd.DataFrame(
    {
        "visit": ["Week 4"] * 4 + ["Week 8"] * 4,
        "variable": ["Age", "Age", "Sex", "Sex"] * 2,
        "stat": ["Mean", "SD", "F", "M"] * 2,
        "a": [str(n) for n in range(10, 18)],
        "b": [str(n) for n in range(20, 28)],
    }
)
WANT = {
    ("Week 4", "Age", "Mean", "a"): "10", ("Week 4", "Age", "Mean", "b"): "20",
    ("Week 4", "Age", "SD", "a"): "11", ("Week 4", "Age", "SD", "b"): "21",
    ("Week 4", "Sex", "F", "a"): "12", ("Week 4", "Sex", "F", "b"): "22",
    ("Week 4", "Sex", "M", "a"): "13", ("Week 4", "Sex", "M", "b"): "23",
    ("Week 8", "Age", "Mean", "a"): "14", ("Week 8", "Age", "Mean", "b"): "24",
    ("Week 8", "Age", "SD", "a"): "15", ("Week 8", "Age", "SD", "b"): "25",
    ("Week 8", "Sex", "F", "a"): "16", ("Week 8", "Sex", "F", "b"): "26",
    ("Week 8", "Sex", "M", "a"): "17", ("Week 8", "Sex", "M", "b"): "27",
}  # fmt: skip
GROUPS = {"row_groups": ["visit", "variable"], "row_labels": "stat"}


@pytest.mark.parametrize("layout", ["compact", "tabular"])
def test_each_number_has_its_labels_in_every_layout(layout):
    assert heard(tr.Report(DATA, **GROUPS, layout=layout)._repr_html_()) == WANT


def test_repeated_names_say_the_same():
    report = tr.Report(DATA, **GROUPS, layout="tabular").row_groups(repeat=True)
    assert heard(report._repr_html_()) == WANT


def test_one_line_of_headers_and_no_groups():
    few = DATA.iloc[:2].drop(columns=["visit", "variable"])
    html = tr.Report(few, row_labels="stat")._repr_html_()
    assert heard(html) == {
        ("Mean", "a"): "10", ("Mean", "b"): "20",
        ("SD", "a"): "11", ("SD", "b"): "21",
    }  # fmt: skip
    assert 'scope="row"' in html and "headers=" not in html  # no more than needed
    assert ' id="' not in html  # two such tables on a web page would share it


def test_a_header_over_several_columns():
    report = tr.Report(DATA.iloc[:4].drop(columns="visit"), row_labels="stat",
                       row_groups="variable")  # fmt: skip
    report = report.column_headers({"Dose": {"a": "Low", "b": "High"}})
    assert heard(report._repr_html_()) == {
        ("Age", "Mean", "Dose", "Low"): "10", ("Age", "Mean", "Dose", "High"): "20",
        ("Age", "SD", "Dose", "Low"): "11", ("Age", "SD", "Dose", "High"): "21",
        ("Sex", "F", "Dose", "Low"): "12", ("Sex", "F", "Dose", "High"): "22",
        ("Sex", "M", "Dose", "Low"): "13", ("Sex", "M", "Dose", "High"): "23",
    }  # fmt: skip


def test_a_header_over_some_columns_does_not_hold_for_the_next_one():
    """Also without groups, where only ``scope`` says it."""
    few = pd.DataFrame({"s": ["SD"], "a": ["1"], "b": ["2"], "c": ["3"], "d": ["4"]})
    for more, first in (({}, ()), ({"row_groups": "g"}, ("All",))):
        report = tr.Report(few.assign(g="All") if more else few, row_labels="s", **more)
        report = report.column_headers({"Dose": {"a": "Low", "b": "High"}})
        assert heard(report._repr_html_()) == {
            (*first, "SD", "Dose", "Low"): "1", (*first, "SD", "Dose", "High"): "2",
            (*first, "SD", "c"): "3", (*first, "SD", "d"): "4",
        }  # fmt: skip
        report = report.column_headers({"Safety": {"c": "Any", "d": "None"}})
        assert heard(report._repr_html_()) == {
            (*first, "SD", "Dose", "Low"): "1", (*first, "SD", "Dose", "High"): "2",
            (*first, "SD", "Safety", "Any"): "3", (*first, "SD", "Safety", "None"): "4",
        }  # fmt: skip


def test_groups_without_row_labels():
    few = DATA.iloc[[0, 4]].drop(columns=["variable", "stat"])
    html = tr.Report(few, row_groups="visit")._repr_html_()
    assert heard(html) == {
        ("Week 4", "a"): "10", ("Week 4", "b"): "20",
        ("Week 8", "a"): "14", ("Week 8", "b"): "24",
    }  # fmt: skip
    assert html.count(" headers=") == 4  # none for the empty line between the visits


def test_a_group_of_one_row_with_its_own_name_on_one_line():
    """The name of the group before it does not hold for it."""
    data = pd.DataFrame(
        {
            "class": ["Eye", "Eye", "Skin"], "term": ["Red", "Dry", "Skin"],
            "a": ["1", "2", "3"],
        }
    )  # fmt: skip
    report = tr.Report(data, row_groups="class", row_labels="term")
    assert heard(report._repr_html_()) == {
        ("Eye", "Red", "a"): "1", ("Eye", "Dry", "a"): "2", ("Skin", "a"): "3",
    }  # fmt: skip


def test_an_empty_cell_of_results_has_its_headers_too():
    """A reader who stops there hears where it is."""
    data = DATA.assign(a=["", *DATA["a"][1:]])
    html = tr.Report(data, **GROUPS)._repr_html_()
    row = next(r for r in html.split("<tr")[1:] if ">Mean<" in r)
    heads = re.findall(r'<td[^>]* headers="([^"]+)"', row)
    assert [len(one.split()) for one in heads] == [4, 4]


def test_an_indented_row_belongs_to_the_row_above_it():
    """The class has numbers of its own, and the next row without indent ends it."""
    data = pd.DataFrame(
        {
            "term": ["Skin", "Rash", "Mild", "Itch", "Eye", "Any"],
            "level": [0, 1, 2, 1, 0, 0],
            "a": ["1", "2", "3", "4", "5", "6"],
        }
    )
    html = tr.Report(data, row_labels="term", indent="level")._repr_html_()
    assert heard(html) == {
        ("Skin", "a"): "1", ("Skin", "Rash", "a"): "2",
        ("Skin", "Rash", "Mild", "a"): "3", ("Skin", "Itch", "a"): "4",
        ("Eye", "a"): "5", ("Any", "a"): "6",
    }  # fmt: skip


def test_a_list_has_no_row_labels():
    html = tr.Report(DATA.iloc[:2])._repr_html_()
    assert 'scope="row"' not in html
    assert 'scope="col"' in html


def test_two_tables_on_a_web_page_share_no_id():
    one, two = (
        tr.Report(DATA, **GROUPS).title(t)._repr_html_() for t in ("One", "Two")
    )
    ids = [set(re.findall(r' id="([^"]+)"', html)) for html in (one, two)]
    assert ids[0] and ids[1] and not ids[0] & ids[1]


def test_the_same_table_twice_shares_no_id(tmp_path):
    """In a list and in a file."""
    one = tr.Report(DATA, **GROUPS)
    both, long_one = tr.Report([one, one]), tr.Report(long(2, 6), **GROUPS)
    pages = tr.Report([long_one, long_one])._repr_html_()
    assert len(ids := re.findall(r' id="([^"]+)"', pages)) == len({*ids}) > 100
    both.save(tmp_path / "two.html")
    file = (tmp_path / "two.html").read_text()
    for html in (both._repr_html_(), file):
        ids = re.findall(r' id="([^"]+)"', html)
        assert ids and len(ids) == len({*ids})
        for table in re.findall("<table.*?</table>", html, re.S):
            assert heard(table) == WANT


def test_another_look_or_note_gives_other_ids():
    one = tr.Report(DATA, **GROUPS)
    made = (one, one.add_footnote("A note."), one.cells(columns="a", bold=True))
    ids = [{*re.findall(r' id="([^"]+)"', x._repr_html_())} for x in made]
    assert len(set.union(*ids)) == sum(map(len, ids))
    assert "\0" not in one._repr_html_()


def test_the_same_program_makes_the_same_page():
    """Else each run of a notebook would change it."""
    html = {tr.Report(DATA, **GROUPS)._repr_html_() for _ in range(2)}
    assert len(html) == 1


def test_a_file_is_the_same_each_time(tmp_path):
    """So that two versions of a file can be compared."""
    for name in ("a.html", "b.html"):
        tr.Report(DATA, **GROUPS).save(tmp_path / name)
    assert (tmp_path / "a.html").read_bytes() == (tmp_path / "b.html").read_bytes()


def test_each_outer_group_is_a_part_of_the_table():
    html = tr.Report(DATA, **GROUPS)._repr_html_()
    assert html.count("<tbody") == 2
    assert html.count('scope="rowgroup"') == 6  # 2 visits and 4 variables


def long(visits=3, terms=9, grades=5):
    """Each number tells its visit, term and grade: 10203 is 1, 2 and 3."""
    rows = [
        (f"Visit {v}", f"Term {t}", f"Grade {g}", str(v * 10000 + t * 100 + g))
        for v in range(1, visits + 1)
        for t in range(1, terms + 1)
        for g in range(1, grades + 1)
    ]
    return pd.DataFrame(rows, columns=["visit", "variable", "stat", "a"])


def _check_long(seen):
    assert seen
    for labels, number in seen.items():
        v, t, g = (int(re.findall(r"\d+", one)[0]) for one in labels[:3])
        assert int(number) == v * 10000 + t * 100 + g
        assert labels[3:] == ("a",)
        assert all(x.split(" (")[0] == x.removesuffix(" (continued)") for x in labels)


@pytest.mark.parametrize("sizes", [(3, 9, 5), (2, 3, 77)])
@pytest.mark.parametrize("layout", ["compact", "tabular", {"variable": "tabular"}])
def test_each_page_of_a_long_table_on_a_screen(layout, sizes):
    """The label of a page before is hidden, so the one printed again counts."""
    html = tr.Report(long(*sizes), **GROUPS, layout=layout)._repr_html_()
    pages = html.count("<tbody")
    assert pages > 2 and "trp-again" in html
    seen = [heard(html, page) for page in range(1, pages + 1)]
    for one in seen:
        _check_long(one)
    assert sum(map(len, seen)) == math.prod(sizes)
    whole = heard(html)
    _check_long(whole)
    assert len(whole) == math.prod(sizes)


def test_a_page_that_starts_with_an_indented_row():
    data = long(1, 40).query("stat != 'Grade 5'")
    data = data.assign(level=(data["stat"] != "Grade 1") * 1)
    data["stat"] = data["stat"].where(data["level"] == 1, data["variable"])
    html = tr.Report(data[["stat", "level", "a"]], row_labels="stat",
                     indent="level")._repr_html_()  # fmt: skip
    pages = html.count("<tbody")
    seen = [x for page in range(1, pages + 1) for x in heard(html, page).items()]
    assert len(seen) == 40 * 4
    for labels, number in seen:
        t, g = int(number) // 100 % 100, int(number) % 100
        want = [f"Term {t}", *[f"Grade {g}"] * (g > 1), "a"]
        assert [x.removesuffix(" (continued)") for x in labels] == want
    assert any("(continued)" in " ".join(labels) for labels, _ in seen)


def test_a_page_that_starts_inside_a_group_with_indented_rows():
    """The group has a column of its own, and the row printed again names it too."""
    rows = [
        (f"Visit {v}", *row)
        for v in (1, 2)
        for t in range(1, 8)
        for row in [
            (f"Term {v}.{t}", 0, f"Visit {v}|Term {v}.{t}"),
            *(
                (f"Grade {v}.{t}.{g}", 1, f"Visit {v}|Term {v}.{t}|Grade {v}.{t}.{g}")
                for g in range(1, 9)
            ),
        ]
    ]
    data = pd.DataFrame(rows, columns=["visit", "stat", "level", "a"])
    for layout in ("tabular", "compact"):
        report = tr.Report(data, row_labels="stat", indent="level",
                           row_groups="visit", layout=layout)  # fmt: skip
        html = report._repr_html_()
        pages = html.count("<tbody")
        seen = [x for page in range(1, pages + 1) for x in heard(html, page).items()]
        assert pages > 2 and len(seen) == len(data)
        for labels, number in seen:
            said = [x.removesuffix(" (continued)") for x in labels]
            assert said == [*number.split("|"), "a"]


def test_a_page_that_starts_inside_three_levels_of_rows():
    rows = [
        ("Visit 1", *row)
        for c in range(1, 4)
        for row in [
            (f"Class {c}", 0, f"Class {c}"),
            *(
                one
                for t in range(1, 3)
                for one in [
                    (f"Term {c}.{t}", 1, f"Class {c}|Term {c}.{t}"),
                    *(
                        (f"Grade {n}", 2, f"Class {c}|Term {c}.{t}|Grade {n}")
                        for n in range(c * 1000 + t * 100, c * 1000 + t * 100 + 40)
                    ),
                ]
            ),
        ]
    ]
    data = pd.DataFrame(rows, columns=["visit", "stat", "level", "a"])
    html = tr.Report(data, row_labels="stat", indent="level", row_groups="visit",
                     layout="tabular")._repr_html_()  # fmt: skip
    pages = html.count("<tbody")
    seen = [x for page in range(1, pages + 1) for x in heard(html, page).items()]
    assert pages > 2 and len(seen) == len(data)
    for labels, number in seen:
        said = [x.removesuffix(" (continued)") for x in labels]
        assert said == ["Visit 1", *number.split("|"), "a"]


def test_groups_of_great_tables_in_a_column():
    gt = GT(DATA.iloc[:4].drop(columns="visit"), rowname_col="stat",
            groupname_col="variable").tab_options(row_group_as_column=True)  # fmt: skip
    assert heard(tr.Report(gt)._repr_html_()) == {
        ("Age", "Mean", "a"): "10", ("Age", "Mean", "b"): "20",
        ("Age", "SD", "a"): "11", ("Age", "SD", "b"): "21",
        ("Sex", "F", "a"): "12", ("Sex", "F", "b"): "22",
        ("Sex", "M", "a"): "13", ("Sex", "M", "b"): "23",
    }  # fmt: skip


def test_a_footnote_has_no_header():
    report = tr.Report(DATA.iloc[:2, 2:], row_labels="stat").add_footnote("A note.")
    assert heard(report._repr_html_())[()] == "A note."


def test_the_stub_and_the_groups_of_great_tables():
    gt = GT(DATA.assign(row=DATA["visit"] + DATA["stat"]).iloc[:4],
            rowname_col="stat", groupname_col="variable")  # fmt: skip
    gt = gt.cols_hide(["visit", "row"]).tab_spanner("Dose", ["a", "b"])
    gt = gt.tab_header("A title", "No header of a column")
    assert heard(tr.Report(gt)._repr_html_()) == {
        (): "No header of a column",  # the title stands for itself
        ("Age", "Mean", "Dose", "a"): "10", ("Age", "Mean", "Dose", "b"): "20",
        ("Age", "SD", "Dose", "a"): "11", ("Age", "SD", "Dose", "b"): "21",
        ("Sex", "F", "Dose", "a"): "12", ("Sex", "F", "Dose", "b"): "22",
        ("Sex", "M", "Dose", "a"): "13", ("Sex", "M", "Dose", "b"): "23",
    }  # fmt: skip


def test_quarto_gets_no_marks_for_another_format():
    """It would print the row labels bold."""
    html = fragment(tr.Report(DATA, **GROUPS)._ready()[0].whole(), converted=True)
    assert "headers=" not in html and " id=" not in html
    assert "<th" not in html[html.index("<tbody") :]


def _look(report, path):
    report.save(path / "a.docx")
    with zipfile.ZipFile(path / "a.docx") as file:
        xml = file.read("word/document.xml").decode()
    said = re.search(r"<w:tblPr>.*?</w:tblPr>", xml)[0]
    # The order is that of the standard, else Word repairs the file.
    order = ["w:tblLayout", "w:tblLook", "w:tblCaption"]
    found = [said.index(one) for one in order if one in said]
    assert found == sorted(found) and len(found) >= 2
    look = dict(re.findall(r'w:(\w+)="(\w+)"', re.search(r"<w:tblLook[^>]*>", said)[0]))
    return look


def test_word_marks_the_header_rows_and_the_row_labels(tmp_path):
    named = _look(tr.Report(DATA, **GROUPS).title("T"), tmp_path)
    assert (named["firstRow"], named["firstColumn"]) == ("1", "1")
    assert named["val"] == "06A0"  # the same for an old Word
    bare = _look(tr.Report(DATA), tmp_path)
    assert (bare["firstRow"], bare["firstColumn"]) == ("1", "0")
    assert bare["val"] == "0620"
    none = tr.Report(DATA, **GROUPS).column_headers(visible=False)
    assert _look(none, tmp_path)["firstRow"] == "0"


def test_a_table_in_the_word_file_of_another_program_has_no_such_marks():
    """There a style of that file could print the first column bold."""
    xml = embedded(tr.Report(DATA, **GROUPS)._ready()[0].whole(), lambda *_: "")
    assert re.findall(r"<w:tblLook[^>]*>", xml) == ['<w:tblLook w:val="0000"/>']


def test_a_long_table_with_buttons_is_the_same_in_each_run_of_a_program():
    """And shown twice, the buttons of one copy do not turn the pages of the other."""
    program = """
import tabreport as tr, hashlib
report = tr.Report([{"a": str(i), "b": "x"} for i in range(130)])
first, again = report._repr_html_(), report._repr_html_()
print(hashlib.md5((first + again).encode()).hexdigest())
import re
ids = re.findall(r' id="([^"]+)"', first + again)
assert "radio" in first and len(ids) == len({*ids}) >= 10
"""
    done = [
        subprocess.run([sys.executable, "-c", program], capture_output=True, text=True)
        for _ in range(2)
    ]
    assert not done[0].stderr and done[0].stdout == done[1].stdout != ""


def test_tables_on_one_page_have_ids_of_their_own(tmp_path):
    one = tr.Report(DATA, **GROUPS)
    tr.one_page([one, one]).save(tmp_path / "t.html")
    html = (tmp_path / "t.html").read_text("utf-8")
    ids = re.findall(r' id="([^"]+)"', html)
    assert len(ids) == len({*ids}) >= 10
    assert {x for y in re.findall(r' headers="([^"]+)"', html) for x in y.split()} <= {
        *ids
    }
