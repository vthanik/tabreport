"""The headings of a group again on the next page, with "(continued)"."""

import re
from itertools import pairwise

import pandas as pd
import pytest
from great_tables import GT
from hypothesis import given, settings
from hypothesis import strategies as st
from readers import docx_rows, pdf_lines, rtf_rows
from test_direct import Result

import tabreport as tr
from tabreport._formats.pdf_layout import lay_out
from tabreport._resolve import resolve

MORE = " (continued)"


def nested(classes=3, terms=4, grades=3):
    """Class, term and severity, each in a column of its own."""
    return pd.DataFrame(
        [
            {"soc": f"Class {c}", "term": f"Term {c}.{t}", "grade": f"Grade {g}"}
            for c in range(classes)
            for t in range(terms)
            for g in range(grades)
        ]
    ).assign(n=lambda d: [f"n{i}" for i in range(len(d))])


def indented(classes=3, terms=4, grades=3):
    """The same with all levels in one column, as in tables of adverse events."""
    out, i = [], 0
    for c in range(classes):
        out.append((f"Class {c}", 0, f"c{c}"))
        for t in range(terms):
            out.append((f"Term {c}.{t}", 1, f"t{c}.{t}"))
            for g in range(grades):
                out.append((f"Grade {g}", 2, f"n{i}"))
                i += 1
    return pd.DataFrame(out, columns=["label", "level", "n"])


def small(report, **page):
    """On paper with room for only a few rows."""
    page = {"margins": (2.6, 1, 2.6, 1), "font_size": 10} | page
    return report.title("T").footnote("End.").page(**page)


def bodies(raw):
    """The lines of each page between the header and the note."""
    out = []
    for page in pdf_lines(raw):
        assert page[0] == "T"
        # The notes of a great_tables table stand on its last page only.
        out.append([text for text in page[2:] if text != "End."])
    return out


def level(text):
    return ("Class", "Term", "Grade").index(text.split()[0])


def check(pages):
    """Every page names the class and the term of its first row, once."""
    assert len(pages) >= 3
    here = {}
    for i, page in enumerate(pages):
        assert level(page[-1]) == 2, page  # No heading stands alone at the bottom.
        lead = 0
        while page[lead].endswith(MORE):
            want = here[level(page[lead])]
            assert page[lead] == want + MORE
            lead += 1
        assert lead == level(page[lead]) if i else lead == 0
        for line in page[lead:]:
            assert MORE not in line
            if level(line) < 2:
                here[level(line)] = " ".join(line.split()[:2])
    counts = [line.split()[-1] for page in pages for line in page if "Grade" in line]
    assert counts == [f"n{i}" for i in range(len(counts))]
    assert any(page[0].endswith(MORE) for page in pages)


def by_groups():
    data = nested()
    report = tr.Report(data, columns={"grade": "Label", "n": "N"})
    return report.style(columns="grade", width=3).groups("soc", "term")


def by_group_and_indent():
    data = indented()
    data["soc"] = [
        text if depth == 0 else None
        for text, depth in zip(data["label"], data["level"], strict=True)
    ]
    data["soc"] = data["soc"].ffill()
    data = data[data["level"] > 0].reset_index(drop=True)
    data["level"] -= 1
    report = tr.Report(data, columns={"label": "Label", "n": "N"})
    return report.groups("soc").style(columns="label", indent_by="level", width=3)


def by_indent():
    report = tr.Report(indented(), columns={"label": "Label", "n": "N"})
    return report.style(columns="label", indent_by="level", width=3).page(
        repeat_groups=True
    )


def by_spaces():
    data = indented()
    data["label"] = [
        "  " * depth + text
        for text, depth in zip(data["label"], data["level"], strict=True)
    ]
    said = {"repeat_groups": True, "columns": {"label": "Label", "n": "N"}}
    return tr.Report(Result((data, said))).style(columns="label", width=3)


def as_gt(said, **indent):
    data = indented()
    table = GT(data[["label", "n"]], rowname_col="label").cols_width(label="250px")
    for depth in (1, 2):
        rows = [i for i, one in enumerate(data["level"]) if one == depth]
        table = table.tab_stub_indent(rows, depth * 2)
    return tr.Report(Result((table, said)))


def by_gt_indent():
    return as_gt({"repeat_groups": True})


def by_gt_spaces():
    data = indented()
    data["label"] = [
        "\u00a0" * 3 * depth + text
        for text, depth in zip(data["label"], data["level"], strict=True)
    ]
    table = GT(data[["label", "n"]]).cols_width(label="250px")
    return tr.Report(Result((table, {"repeat_groups": True})))


WAYS = [by_groups, by_group_and_indent, by_indent, by_spaces, by_gt_indent]
WAYS += [by_gt_spaces]


@pytest.mark.parametrize("make", WAYS)
def test_the_open_headings_stand_on_the_next_page(make, made):
    check(bodies(made(small(make()), "pdf")))


@pytest.mark.parametrize("lines", range(1, 9))
def test_wherever_the_page_ends(lines, made):
    # Another title line moves every page break.
    for make in (by_groups, by_indent):
        report = small(make()).title(*["T"] * lines)
        pages = [page[lines + 1 : -1] for page in pdf_lines(made(report, "pdf"))]
        check(pages)


@pytest.mark.parametrize("lines", range(1, 9))
def test_no_heading_stands_alone_when_a_kept_group_is_too_long(lines, made):
    data = indented(classes=2, terms=9)
    data["soc"] = [i // 37 for i in range(len(data))]
    report = tr.Report(data, columns={"label": "Label", "n": "N"})
    report = report.style(columns="label", indent_by="level", width=3)
    report = small(report, keep_together="soc", repeat_groups=True)
    raw = made(report.title(*["T"] * lines), "pdf")
    check([page[lines + 1 : -1] for page in pdf_lines(raw)])


def test_the_words_and_how_to_switch_it_off(made):
    text = str(bodies(made(small(by_groups(), repeat_groups="(cont.)"), "pdf")))
    assert "(cont.)" in text and "continued" not in text
    bare = bodies(made(small(by_groups(), repeat_groups=""), "pdf"))
    assert bare[1][0] == "Class 0" and "(" not in str(bare)
    for make in (by_groups, by_indent, by_gt_indent):
        off = str(bodies(made(small(make(), repeat_groups=False), "pdf")))
        assert "continued" not in off
    with pytest.raises(tr.ReportError, match="repeat_groups= is True, False"):
        by_groups().page(repeat_groups=3)


def test_plain_indents_are_left_alone_unless_asked(made):
    report = tr.Report(indented(), columns={"label": "Label", "n": "N"})
    report = report.style(columns="label", indent_by="level", width=3)
    assert "continued" not in str(bodies(made(small(report), "pdf")))
    assert "continued" not in str(bodies(made(small(as_gt({})), "pdf")))


def test_the_groups_of_a_great_tables_table(made):
    data = nested()[["term", "grade", "n"]]
    table = GT(data, groupname_col="term", rowname_col="grade")
    table = table.cols_width(grade="250px")
    pages = bodies(made(small(tr.Report(table)), "pdf"))
    assert len(pages) >= 3
    headed = [page for page in pages[1:] if page[0].endswith(MORE)]
    assert headed
    for before, page in pairwise(pages):
        if page[0].endswith(MORE):
            last = [line for line in before if line.startswith("Term")][-1]
            assert page[0].removesuffix(MORE) == last.removesuffix(MORE)
        else:
            assert page[0].startswith("Term")
    # A summary of all rows is in no group.
    total = table.grand_summary_rows(fns={"All": lambda d: d.count()})
    assert not any(
        "All" in page[1] and MORE in page[0]
        for page in bodies(made(small(tr.Report(total)), "pdf"))
        if len(page) > 1
    )


def test_a_repeated_heading_holds_no_numbers(made):
    for page in bodies(made(small(by_indent()), "pdf"))[1:]:
        for line in page:
            assert not line.endswith(MORE) or line.count(" ") == 2


def test_a_group_of_one_row_has_no_heading_to_repeat(made):
    # B prints its own name, and the last rows are in no group.
    data = pd.DataFrame(
        {
            "g": ["A"] * 14 + ["B"] + ["C"] * 14 + [""] * 14,
            "x": [f"a{i}" for i in range(14)]
            + ["B"]
            + [f"c{i}" for i in range(14)]
            + [f"d{i}" for i in range(14)],
        }
    )
    report = tr.Report(data, columns=["x"]).groups("g").style(columns="x", width=3)
    pages = bodies(made(small(report, margins=(2.75, 1, 2.75, 1)), "pdf"))
    assert [page[0] for page in pages[1:]] == ["A" + MORE, "C" + MORE, "d3"]
    assert sum(page.count("B") for page in pages) == 1


def test_a_heading_runs_over_the_empty_cells_beside_it(made):
    report = tr.Report(indented(), columns={"label": "Label", "n": "N"})
    report = report.style(columns="label", indent_by="level", width=1.2)
    report = report.style(columns="n", width=3).page(repeat_groups=True)
    assert "Class 0" + MORE in str(bodies(made(small(report), "pdf")))
    # A column with a look of its own keeps its cell.
    for look in ({"background": "#DDEEFF"}, {"border_left": "1pt solid navy"}):
        own = small(report.style(columns="n", **look))
        text = str(bodies(made(own, "pdf")))
        assert "'(continued)'" in text and "Class 0" + MORE not in text


@pytest.mark.parametrize("rows", range(8, 14))
def test_a_page_that_starts_with_such_a_row(rows, made):
    data = pd.DataFrame(
        {
            "g": ["A"] * rows + ["B"] + ["C"] * 3,
            "x": [f"a{i}" for i in range(rows)] + ["B"] + [f"c{i}" for i in range(3)],
        }
    )
    report = tr.Report(data, columns=["x"]).groups("g").style(columns="x", width=3)
    for page in bodies(made(small(report), "pdf")):
        if "A" + MORE in page:
            assert page[1].startswith("a")


def test_the_rows_a_page_has_are_repeated_in_word_too(made):
    report = by_groups().page(rows_per_page=4)
    for kind, read in (("rtf", rtf_rows), ("docx", docx_rows)):
        cells = [row[0] for row in read(made(report, kind))]
        assert cells.count("Class 0" + MORE) == 2
        assert "Term 0.1" + MORE in cells and "Term 0.1" in cells
        assert "Term 0.0" + MORE not in cells
    # A group that starts with the page does not go on.
    whole = [row[0] for row in rtf_rows(made(report.page(rows_per_page=3), "rtf"))]
    assert "Class 0" + MORE in whole and "Class 1" + MORE in whole
    assert not any(text.startswith("Term") and MORE in text for text in whole)
    off = made(report.page(repeat_groups=False), "rtf")
    # As before: the headings are printed again, without words.
    assert [row[0] for row in rtf_rows(off)].count("Class 0") == 3
    flat = by_indent().page(rows_per_page=5)
    cells = [row[0] for row in rtf_rows(made(flat, "rtf"))]
    at = cells.index("Class 0" + MORE)
    assert cells[at + 1].strip() in ("Term 0.1", "Term 0.1" + MORE)
    assert made(flat, "pdf")


def test_a_screen_and_files_without_pages_have_no_such_words(made):
    for kind in ("html", "md", "rtf", "docx"):
        raw = made(by_groups(), kind)
        assert b"continued" not in raw
    assert "continued" not in by_groups()._repr_html_()


def test_a_long_heading_is_counted_with_all_its_lines(made):
    data = nested()
    data["soc"] = data["soc"] + " " + "long words " * 14
    report = tr.Report(data, columns={"grade": "Label", "n": "N"}).groups("soc", "term")
    table = resolve(report._data, small(report)._says)[0]
    layout = lay_out(table)
    room = 8.5 * 72 - 2 * 2.6 * 72
    around = sum(band.height for band in (*layout.head_later, *layout.notes))
    for page in layout.pages:
        assert sum(band.height for band in page) + around <= room + 0.01


def test_no_room_for_the_headings_leaves_them_out(made):
    data = pd.DataFrame({"g": ["one two three " * 60] * 30, "x": ["y"] * 30})
    report = tr.Report(data, columns=["x"]).groups("g").style(columns="x", width=1)
    raw = made(report.page(margins=(3.4, 1, 3.4, 1)), "pdf")
    assert str(pdf_lines(raw)).count("'y'") == 30


@settings(max_examples=60, deadline=4000)
@given(
    depths=st.lists(st.integers(0, 3), min_size=1, max_size=70),
    lines=st.lists(st.integers(1, 12), min_size=70, max_size=70),
    margin=st.floats(2.4, 3.8),
    together=st.booleans(),
)
def test_random_nesting(depths, lines, margin, together):
    data = pd.DataFrame(
        {
            "x": [f"r{i}" + "\nx" * (lines[i] - 1) for i in range(len(depths))],
            "d": depths,
            "k": [i // 9 for i in range(len(depths))],
        }
    )
    report = tr.Report(data, columns=["x"]).style(columns="x", indent_by="d", width=3)
    report = report.page(margins=(margin, 1, margin, 1), repeat_groups=True)
    if together:
        report = report.page(keep_together="k")
    layout = lay_out(resolve(report._data, report._says)[0])
    room = (
        8.5 * 72
        - 2 * round(margin * 1440) / 20
        - sum(b.height for b in layout.head_later)
    )
    seen = []
    for page in layout.pages:
        assert sum(band.height for band in page) <= room + 0.01
        texts = [
            " ".join(s.text for ln in band.boxes[0].lines for s in ln.spans)
            for band in page
        ]
        repeated = [t for t in texts if t.endswith("(continued)")]
        assert texts[: len(repeated)] == repeated
        assert len(texts) > len(repeated)
        seen += [w for t in texts[len(repeated) :] for w in t.split()]
    want = [w for text in data["x"] for w in text.split()]
    assert seen == want


# ---- a listing: each name once, and again on the next page


def listing(**words):
    report = tr.Report(nested(classes=2, terms=4, grades=5))
    return small(report.groups("soc", "term", display="column", **words))


def test_a_page_of_a_listing_starts_with_the_names_of_its_groups(tmp_path):
    listing().save(tmp_path / "t.pdf")
    pages = bodies((tmp_path / "t.pdf").read_bytes())
    assert len(pages) > 2
    count = 0
    for page in pages:
        group = f"Class {count // 20} Term {count // 20}.{count // 5 % 4}"
        assert page[0] == f"{group} Grade {count % 5} n{count}"
        assert sum(line.startswith("Class") for line in page) <= 2
        count += len(page)
    assert count == 40


def test_the_names_stay_away_if_you_say_so(tmp_path):
    listing().page(repeat_groups=False).save(tmp_path / "t.pdf")
    pages = bodies((tmp_path / "t.pdf").read_bytes())
    assert sum(line.startswith("Class") for page in pages for line in page) == 2


def test_the_names_on_the_pages_of_a_notebook():
    html = listing().view(rows=7)._repr_html_()
    again = re.findall(r'<tr class="trp-again".*?</tr>', html)
    firsts = [" ".join(re.sub("<[^>]*>", " ", row).split()) for row in again]
    assert firsts[0] == "Class 0 Term 0.1 Grade 2 n7"
    assert html.count('class="trp-gap"') == len(again) == 5


def test_an_empty_line_does_not_end_a_heading(made):
    """A hidden group only sets the line: the rows below it keep their heading."""
    frame = pd.DataFrame(
        {
            "label": ["High", *(f"P{i}" for i in range(12)), "n", "Mean"],
            "level": [0] + [1] * 14,
            "part": ["values"] * 13 + ["statistics"] * 2,
            "n": [f"n{i}" for i in range(15)],
        }
    )
    report = (
        tr.Report(frame, columns={"label": "Subject", "n": "n"})
        .groups("part", display="column", blank_line=True)
        .style(columns="label", indent_by="level", width=3)
        .page(repeat_groups=True, rows_per_page=13)
    )
    pages = bodies(made(small(report, margins=(1, 1, 1, 1)), "pdf"))
    assert [page[0].split()[0] for page in pages] == ["High", "High"]
    assert pages[1][0].endswith(MORE) and pages[1][1].startswith("n ")
