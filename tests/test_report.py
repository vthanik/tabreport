"""The steps, their checks, and what a table looks like after them."""

import ast
import datetime as dt
import io
import pickle
import warnings
from pathlib import Path

import narwhals as nw
import pandas as pd
import polars as pl
import polars.selectors as cs
import pytest
from tables import ARMS, demo

import tabreport as tr
from tabreport._formats import pdf_fonts
from tabreport._measure import em
from tabreport._resolve import resolve

SCORES = {
    "country": ["A", "B", "C"],
    "2022": [1, -2, 3],
    "2023": [4, None, 6],
    "2024": [None, 8, -9],
}


def table_of(report):
    return resolve(report._data, report._says)[0]


def texts(report):
    """The text of every body cell, without the spaces that line numbers up."""
    return [
        [c.plain.replace("\u00a0", "").strip() for c in row.cells]
        for row in table_of(report).body
    ]


def looks(report, name):
    """One setting of every body cell."""
    return [[getattr(c.look, name) for c in row.cells] for row in table_of(report).body]


def small(**columns):
    return tr.Report(pd.DataFrame(columns or {"a": ["x", "y"], "n": [1, 2]}))


# ---- columns ----------------------------------------------------------------


def test_columns_pick_order_and_label():
    report = tr.Report(pd.DataFrame(SCORES), columns={"2023": "Now", "country": "Land"})
    table = table_of(report)
    assert [c.plain for c in table.header[0].cells] == ["Now", "Land"]
    assert texts(report)[0] == ["4", "A"]
    assert "not shown: 2022, 2024" in repr(report)


def test_wrong_names_say_what_was_meant():
    data = tr.data.demographics()
    with pytest.raises(ValueError, match="Did you mean 'placebo'"):
        tr.Report(data, columns=["placbo"])
    with pytest.raises(tr.ReportError, match="The columns are"):
        tr.Report(pd.DataFrame({"a": [1]})).groups("zzzz")
    with pytest.raises(ValueError, match=r"columns=\['a'\]"):
        tr.Report(pd.DataFrame({"a": [1]}), columns="a")


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (pd.DataFrame(), "no columns"),
        ([1, 2], "needs a data frame"),
        (
            pd.DataFrame([[1, 2]], columns=pd.MultiIndex.from_tuples([(1, 2), (1, 3)])),
            "several levels",
        ),
        (pd.DataFrame({"a": [1]}, index=["row name"]), "reset_index"),
        (pd.DataFrame({"a": [1]}).rename_axis("id"), "reset_index"),
        (pd.DataFrame([[1, 2]], columns=["a", "a"]), "a"),
        (pd.DataFrame([[1, 2]], columns=[0, 1]), "text"),
    ],
)
def test_data_that_cannot_be_printed(data, message):
    with pytest.raises(tr.ReportError, match=message):
        tr.Report(data)


def test_a_filtered_frame_needs_no_reset_index():
    data = pd.DataFrame({"a": [3, 1, 2]}).sort_values("a").query("a > 1")
    assert texts(tr.Report(data)) == [["2"], ["3"]]


def test_the_data_is_copied():
    data = pd.DataFrame({"a": ["x"]})
    report = tr.Report(data)
    data.loc[0, "a"] = "changed"
    assert texts(report) == [["x"]]
    assert looks(report.style(rows=lambda df: df["a"] == "x", bold=True), "bold") == [
        [True]
    ]


# ---- values -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (5988.0, "5988"),
        (100000.0, "100000"),
        (0.1 + 0.2, "0.3"),
        (1 / 3, "0.333333333333333"),
        (-0.0, "0"),
        (1e15, "1000000000000000"),
        (123456789012345678, "123456789012345678"),
        (True, "True"),
        (dt.date(2026, 1, 3), "2026-01-03"),
        (dt.datetime(2026, 1, 3), "2026-01-03"),
        (dt.datetime(2026, 1, 3, 4, 5), "2026-01-03 04:05:00"),
        ("p*", "p*"),
    ],
)
def test_how_a_value_prints(value, text):
    assert texts(tr.Report(pd.DataFrame({"a": [value]}))) == [[text]]
    assert texts(tr.Report(pl.DataFrame({"a": [value]}))) == [[text]]


def test_a_short_float_prints_the_digits_it_has():
    data = pd.DataFrame({"a": [0.1, 2.5, None]}, dtype="float32")
    assert texts(tr.Report(data)) == [["0.1"], ["2.5"], [""]]


@pytest.mark.parametrize("missing", [None, float("nan"), pd.NaT, pd.NA])
def test_every_missing_value_prints_as_missing(missing):
    data = pd.DataFrame({"a": pd.Series([missing, "x"], dtype=object)})
    assert texts(tr.Report(data)) == [[""], ["x"]]
    assert texts(tr.Report(data).style(missing="-")) == [["-"], ["x"]]


def test_whole_numbers_beside_a_missing_value_stay_whole():
    assert texts(tr.Report(pd.DataFrame({"a": [1, None]}))) == [["1"], [""]]


def test_format():
    data = pd.DataFrame({"a": [0.125, 1234.5], "b": ["x", "y"]})
    report = tr.Report(data).style(columns="a", format=",.2f")
    assert texts(report) == [["0.12", "x"], ["1,234.50", "y"]]
    upper = tr.Report(data).style(columns="b", format=str.upper)
    assert texts(upper)[0][1] == "X"
    with pytest.raises(ValueError, match="column 'b' on the value 'x'") as caught:
        table_of(tr.Report(data).style(columns="b", format=".2f"))
    assert isinstance(caught.value.__cause__, ValueError)


def test_control_characters_are_removed_with_a_warning():
    with pytest.warns(tr.ReportWarning, match="column 'a'"):
        assert texts(small(a=["x\x07y"])) == [["xy"]]


def test_markdown_only_where_asked():
    report = small(a=["**b**"])
    assert texts(report) == [["**b**"]]
    marked = table_of(report.style(columns="a", format=tr.markdown))
    (piece,) = marked.body[0].cells[0].text
    assert (piece.text, piece.look.bold) == ("b", True)


def test_no_rows():
    report = tr.Report(pd.DataFrame({"a": [], "b": []}))
    assert texts(report) == [["No data available to report"]]
    assert table_of(report).body[0].cells[0].columns == 2


# ---- title, footnote, show_n, groups -----------------------------------------


def test_titles_replace_and_notes_add():
    report = small().title("one").title("two", "three")
    report = report.footnote("a").footnote("b", "c")
    table = table_of(report)
    assert [t.text[0].text for t in table.titles] == ["two", "three"]
    assert [n.text[0].text for n in table.notes] == ["a", "b", "c"]


def test_a_note_can_be_the_first_or_the_last_one():
    report = small().footnote("CI, ...", position="last").footnote("plain")
    report = report.footnote("marked", columns="a").footnote(
        "Source: x", position="first"
    )
    texts = ["".join(p.text for p in n.text) for n in table_of(report).notes]
    assert texts == ["Source: x", "plain", texts[2], "CI, ..."]
    assert texts[2].endswith("marked")
    for wrong in ({"columns": "a"}, {"own_page": True}):
        with pytest.raises(tr.ReportError, match="without a place"):
            small().footnote("x", position="first", **wrong)
    with pytest.raises(tr.ReportError, match="'first' or 'last'"):
        small().footnote("x", position="top")


def test_braces():
    assert table_of(small().title("{{x}}")).titles[0].text[0].text == "{x}"
    with pytest.raises(ValueError, match="write it twice"):
        table_of(small().title("{x}"))


def test_show_n():
    report = tr.Report(tr.data.demographics(), columns=ARMS)
    first = report.show_n({"placebo": 86, "drug_50": 96}, text="(N={n})")
    table = table_of(first.show_n({"drug_50": 97}))
    assert [c.plain for c in table.header[0].cells] == [
        "Placebo\n(N=86)",
        "Drug 50\n(N=97)",
        "Drug 100",
        "Total",
    ]
    with pytest.raises(ValueError, match="is not shown"):
        report.show_n({"variable": 1})
    with pytest.raises(ValueError, match=r"Write \{n\}"):
        report.show_n({"placebo": 1}, text="N={N}")


def test_groups():
    report = small(g=["A", "A", "B", "", "D"], x=["1", "2", "B", "z", "w"])
    report = report.groups("g")
    table = table_of(report)
    assert texts(report) == [
        ["A"],
        ["1"],
        ["2"],
        [""],
        ["B"],
        [""],
        ["z"],
        [""],
        ["D"],
        ["w"],
    ]
    assert [r.kind for r in table.body] == [
        "group",
        "body",
        "body",
        "blank",
        "body",
        "blank",
        "body",
        "blank",
        "group",
        "body",
    ]
    assert [r.cells[0].indent for r in table.body if r.kind == "body"] == [
        1,
        1,
        0,
        0,
        1,
    ]
    close = report.groups("g", blank_line=False)
    assert "blank" not in [r.kind for r in table_of(close).body]


# ---- style ------------------------------------------------------------------


@pytest.mark.parametrize(
    "rows",
    [
        {"country": "B"},
        {"country": ["B", "Z"]},
        nw.col("country") == "B",
        lambda df: df["country"] == "B",
    ],
)
@pytest.mark.parametrize("frame", [pd.DataFrame, pl.DataFrame])
def test_rows(rows, frame):
    report = tr.Report(frame(SCORES)).style(rows=rows, columns="2022", bold=True)
    assert looks(report, "bold") == [[None] * 4, [None, True, None, None], [None] * 4]


def test_rows_with_the_conditions_of_each_library():
    want = [[None], [True], [True]]
    pandas = tr.Report(pd.DataFrame({"n": [1, 2, 3]}))
    assert looks(pandas.style(rows=pd.col("n") > 1, bold=True), "bold") == want
    polars = tr.Report(pl.DataFrame({"n": [1, 2, 3]}))
    assert looks(polars.style(rows=pl.col("n") > 1, bold=True), "bold") == want


@pytest.mark.parametrize(
    "cells",
    [
        [pl.col(col).is_null() for col in ["2023", "2024"]],
        pl.col("2023", "2024").is_null(),
        cs.last().is_null() | cs.last().is_null(),
        lambda df: df[["2023", "2024"]].select(pl.all().is_null()),
    ],
)
def test_cells_in_polars(cells):
    report = tr.Report(pl.DataFrame(SCORES)).style(cells=cells, background="lightgray")
    got = looks(report, "background")
    assert got[0][3] == "#D3D3D3"
    assert got[0][:3] == [None] * 3


def test_cells_in_pandas():
    report = tr.Report(pd.DataFrame(SCORES)).style(
        cells=lambda df: df[["2022", "2023", "2024"]] < 0, color="red"
    )
    assert looks(report, "color") == [
        [None] * 4,
        [None, "#FF0000", None, None],
        [None, None, None, "#FF0000"],
    ]


@pytest.mark.parametrize(
    ("frame", "place", "message"),
    [
        (pd.DataFrame, {"rows": pl.col("2022") > 1}, "Use a function"),
        (pd.DataFrame, {"cells": pl.col("2022") > 1}, "Use a function"),
        (pd.DataFrame, {"rows": pd.Series([True, False, True])}, "worked out before"),
        (pd.DataFrame, {"cells": pd.DataFrame(SCORES).isna()}, "worked out before"),
        (pl.DataFrame, {"rows": pl.Series([True, False, True])}, "worked out before"),
        (pd.DataFrame, {"cells": {"country": "A"}}, "use rows="),
        (pd.DataFrame, {"cells": lambda df: df[["2022"]]}, "true or false"),
        (pd.DataFrame, {"cells": lambda df: df["2022"] < 0}, "names of the columns"),
        (pd.DataFrame, {"rows": lambda df: [True]}, "1 values for 3 rows"),
        (pd.DataFrame, {"rows": lambda df: df["zz"] > 1}, "rows= failed"),
        (pd.DataFrame, {"rows": {"zz": 1}}, "no column 'zz'"),
        (pd.DataFrame, {"cells": lambda df: df < 0, "columns": "2022"}, "used alone"),
        (pl.DataFrame, {"rows": pl.col("2022", "2023") > 0}, "one condition"),
    ],
)
def test_wrong_places(frame, place, message):
    with pytest.raises(tr.ReportError, match=message):
        tr.Report(frame(SCORES)).style(**place, bold=True)


def test_no_match_warns_for_rows_and_not_for_cells():
    report = tr.Report(pl.DataFrame(SCORES))
    with pytest.warns(tr.ReportWarning, match="matches no row") as caught:
        report.style(rows={"country": "Z"}, bold=True)
    assert caught[0].filename == __file__
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        report.style(cells=pl.col("2022") > 100, bold=True)


def test_the_later_style_wins_and_none_changes_nothing():
    report = small().style(bold=True, color="red").style(columns="n", color="blue")
    assert looks(report, "color")[0] == ["#FF0000", "#0000FF"]
    assert looks(report, "bold")[0] == [True, True]
    again = report.style(bold=None, color="blue")
    assert looks(again, "bold")[0] == [True, True]
    with pytest.raises(ValueError, match="needs a setting"):
        report.style(bold=None)


@pytest.mark.parametrize(
    ("settings", "message"),
    [
        ({}, "needs a setting"),
        ({"color": "reddish"}, "not a colour"),
        ({"bold": "yes"}, "True or False"),
        ({"align": "middle"}, "align="),
        ({"width": "4"}, "width="),
        ({"width": "0%"}, "width="),
        ({"width": -1}, "width="),
        ({"indent_by": "a"}, "must hold numbers"),
        ({"rows": {"a": "x"}, "width": 1}, "whole columns"),
        ({"cells": lambda df: df == 1, "format": ".1f"}, "whole columns"),
        ({"columns": "zz", "bold": True}, "no column 'zz'"),
    ],
)
def test_wrong_settings(settings, message):
    with pytest.raises(ValueError, match=message):
        small().style(**settings)


def test_every_step_returns_a_new_report():
    first = small()
    before = table_of(first)
    first.title("t").style(bold=True).page(font_size=8).footnote("n").groups("a")
    assert table_of(first) == before


# ---- widths and page --------------------------------------------------------


def test_text_wraps_when_the_table_is_too_wide():
    long = "many words that go on " * 12
    table = table_of(small(a=[long], b=[long], c=["x"]))
    assert sum(table.widths) == pytest.approx(9.0)
    # The least width of a column, and 1 pt.
    assert table.widths[2] == pytest.approx(0.3 + 1 / 72)


def test_numbers_stay_on_one_line_while_words_can_wrap():
    words = ["many words that go on " * 12]

    def widths(a):
        report = small(a=a, b=["199 (78.3)"], c=["52 (60.5)"])
        report = report.show_n({"b": 254, "c": 86}).pipe(tr.journal)
        return table_of(report).widths

    alone, table = widths(["x"]), widths(words)
    assert sum(table) == pytest.approx(6.5)
    assert table[1:] == pytest.approx(alone[1:])


def test_numbers_wrap_when_nothing_else_makes_the_table_fit():
    many = {f"c{i}": ["100 (100.0)"] for i in range(9)}
    report = small(**many).show_n(dict.fromkeys(many, 100)).pipe(tr.journal)
    assert sum(table_of(report).widths) == pytest.approx(6.5)


def test_a_warning_when_it_cannot_fit():
    with pytest.warns(tr.ReportWarning, match="wider than the page"):
        table_of(small(a=["x" * 60], b=["y" * 60]))


def lines_of(report, name):
    """The label of a column as a PDF breaks it."""
    from tabreport._formats.pdf_layout import lay_out

    table = table_of(report)
    at = [n for n, _ in report._says.columns].index(name)
    band = lay_out(table).head[-1]
    return ["".join(p.text for p in line.spans) for line in band.boxes[at].lines]


def test_the_line_breaks_of_a_label_say_how_wide_it_is():
    label = "Unique identifier/\nDay of the visit"
    report = small(day=["2026-04-07"], n=["1"])
    report = tr.Report(report._data.frame, columns={"day": label, "n": "N"})
    assert lines_of(report, "day") == ["Unique identifier/", "Day of the visit"]
    # Then other columns wrap, not the label.
    long = pd.DataFrame({"day": ["1"], "a": ["many words " * 30], "b": ["more " * 50]})
    full = tr.Report(long, columns={"day": label, "a": "A", "b": "B"})
    assert lines_of(full, "day") == ["Unique identifier/", "Day of the visit"]
    assert sum(table_of(full).widths) == pytest.approx(9.0)


def test_numbers_stay_whole_where_the_labels_cannot():
    label = "A line of a label that is wide/\nand one more"
    data = pd.DataFrame({f"t{i}": ["some words " * 9] for i in range(5)})
    data["n"] = ["199 (78.3)"]
    report = tr.Report(data, columns={name: label for name in data} | {"n": "N"})
    report = report.style(columns="n", align="center").show_n({"n": 254})
    table = table_of(report)
    assert sum(table.widths) == pytest.approx(9.0)
    need = (em("199 (78.3)", "Courier New") * 9 / 1000 + 10.8) / 72
    assert table.widths[-1] >= need - 1e-9
    assert len(lines_of(report, "t0")) > 2


def test_a_long_label_takes_free_room():
    label = "First day on which the subject felt well again"
    data = pd.DataFrame({"day": ["2026-04-07"], "n": ["1"], "c": ["x"]})
    report = tr.Report(data, columns={"day": label, "n": "N", "c": "C"})
    assert len(lines_of(report, "day")) == 2
    # With less room there are more lines, but no wrapped text.
    data["c"] = ["x" * 75]
    less = table_of(tr.Report(data, columns={"day": label, "n": "N", "c": "C"}))
    alone = table_of(tr.Report(data[["c"]])).widths[0]
    assert sum(less.widths) <= 9.0 and less.widths[2] >= alone - 1 / 72
    # Also if other text must wrap for it, it has no more than four.
    data["c"] = ["many words " * 30]
    full = tr.Report(data, columns={"day": label, "n": "N", "c": "C"})
    assert len(lines_of(full, "day")) == 4
    # A short label does not make its column wider than the text.
    short = tr.Report(data, columns={"day": "Day", "n": "N", "c": "C"})
    assert table_of(short).widths[0] < 1.1


def test_the_line_of_the_numbers_never_breaks():
    data = pd.DataFrame({"a": ["x"], "n": ["1"]})
    report = tr.Report(data, columns={"a": "", "n": "Drug"})
    report = report.show_n({"n": 1234}, text="(N = {n})")
    assert lines_of(report, "n") == ["Drug", "(N = 1234)"]


@pytest.mark.parametrize("full", [True, False])
def test_a_time_stays_beside_its_date(full):
    stamp = "2026-04-07 13:05"
    data = pd.DataFrame(
        {"start": [stamp], "stop": [f"Recovered/\n{stamp}"], "t": ["some words " * 9]}
    )
    report = tr.Report(data).page(full_width=full)
    widths = table_of(report).widths
    need = (em(stamp, "Courier New") * 9 / 1000 + 10.8) / 72
    assert sum(widths) == pytest.approx(9.0)
    assert min(widths[:2]) >= need - 1e-9
    # Only if nothing else helps, it breaks.
    many = pd.DataFrame({f"c{i}": [stamp] for i in range(8)})
    assert sum(table_of(tr.Report(many)).widths) == pytest.approx(9.0)


def test_widths_you_set():
    table = table_of(
        small().style(columns="a", width="50%").style(columns="n", width=1)
    )
    assert table.widths == (4.5, 1)


def test_page_changes_only_what_it_names():
    report = small().page(font="Arial", margins=0.5).page(font_size=8, size="a4")
    page = table_of(report).page
    assert (page.font, page.font_size, page.margins) == ("Arial", 8.0, (0.5,) * 4)
    for wrong in (
        {"font": ""},
        {"size": "a3"},
        {"margins": 6},
        {"font_size": 0},
        {"margins": (1, 2)},
        {"orientation": "up"},
    ):
        with pytest.raises(ValueError):
            small().page(**wrong)


# ---- pipe and save ----------------------------------------------------------


def test_pipe():
    assert "t" in repr(small().pipe(lambda r, t: r.title(t), "t"))
    with pytest.raises(ValueError, match="must return the report"):
        small().pipe(lambda r: None)


def test_save_writes_every_format(tmp_path):
    report = small()
    files = [tmp_path / "a.PDF", str(tmp_path / "b.rtf"), tmp_path / "c.docx"]
    assert report.save(*files) is report
    starts = [Path(f).read_bytes()[:4] for f in files]
    assert starts == [b"%PDF", b"{\\rt", b"PK\x03\x04"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.PDF", "b.rtf", "c.docx"]


def test_save_to_memory():
    out = io.BytesIO()
    small().save(out, format="rtf")
    assert out.getvalue().startswith(b"{\\rtf1")
    with pytest.raises(ValueError, match="name the format"):
        small().save(io.BytesIO())


def test_wrong_files(tmp_path):
    with pytest.raises(ValueError, match="does not exist"):
        small().save(tmp_path / "no" / "a.rtf")
    with pytest.raises(ValueError, match="named twice"):
        small().save(tmp_path / "a.rtf", tmp_path / "." / "a.rtf")
    with pytest.raises(ValueError, match=r"\.html, \.md, \.png or \.xlsx"):
        small().save(tmp_path / "a.xls")
    with pytest.raises(ValueError, match="name of a file"):
        small().save()
    assert list(tmp_path.iterdir()) == []


def test_an_error_leaves_the_old_files(tmp_path, monkeypatch):
    old = tmp_path / "a.rtf"
    old.write_text("old")
    monkeypatch.setattr(pdf_fonts, "_FACES", {})
    monkeypatch.setattr(pdf_fonts, "_folders", lambda: iter([]))
    monkeypatch.setattr(pdf_fonts, "installed", lambda font: None)
    with pytest.raises(tr.ReportError):
        small().save(old, tmp_path / "a.pdf")
    assert old.read_text() == "old"
    assert [p.name for p in tmp_path.iterdir()] == ["a.rtf"]


def test_a_file_that_cannot_be_replaced_is_named(tmp_path):
    (tmp_path / "b.rtf").mkdir()
    with pytest.raises(tr.ReportError, match=r"Not saved: .*b\.rtf.*Saved: .*a\.rtf"):
        small().save(tmp_path / "a.rtf", tmp_path / "b.rtf")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.rtf", "b.rtf"]


def test_a_report_can_go_to_another_process():
    report = demo()
    again = pickle.loads(pickle.dumps(report))
    assert table_of(again) == table_of(report)


def test_a_figure_can_go_to_another_process():
    import matplotlib.figure

    from tabreport._picture import image_size

    plot = matplotlib.figure.Figure(figsize=(4, 2))
    plot.subplots().plot([1, 2])
    plot.hook = lambda: None  # As a package may add to its figures. pickle refuses it.

    class Result:
        frame = pd.DataFrame({"x": [1, 2]})
        alt = "A line"

        def __tabreport__(self):
            return plot, {"footnotes": ["Source: ADTTE."], "alt": self.alt}

    report = tr.figure(Result(), dpi=150).title("Figure 1")
    again = pickle.loads(pickle.dumps(report))
    assert again.frame.equals(Result.frame)
    page, was = (one._paged(one._says)[0] for one in (again, report))
    assert (page.titles, page.notes) == (was.titles, was.notes)
    image, first = (one.body[0].cells[0].text[0].image for one in (page, was))
    assert (image.alt, image.width, image.height) == ("A line", *image_of(first))
    assert image_size(image.data) == (600, 300)  # 4 x 2 inches with 150 dots each.


def image_of(image):
    return image.width, image.height


# ---- how the package is built -----------------------------------------------


def test_writers_know_only_the_finished_table():
    folder = Path(tr.__file__).parent / "_formats"
    allowed = {"_model", "_measure", "_errors", "_text", "", "pdf_fonts", "pdf_layout"}
    allowed |= {"html_pages", "pdf"}
    for file in folder.glob("*.py"):
        for node in ast.walk(ast.parse(file.read_text("utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.level:
                assert (node.module or "") in allowed, file.name


def test_importing_loads_neither_reportlab_nor_a_data_library():
    import subprocess
    import sys

    code = (
        "import sys, tabreport; "
        "print([m for m in ('reportlab', 'pandas', 'polars', 'markdown_it') "
        "if m in sys.modules])"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert done.stdout.strip() == "[]"


@pytest.mark.parametrize(
    "wrong",
    [
        lambda: tr.Report(pd.DataFrame({"a": [1]}), columns=["a", "a"]),
        lambda: tr.Report(pd.DataFrame({"a": [1]}), columns=[]),
        lambda: tr.Report(pd.DataFrame({"a": [1]}), columns={"a": 1}),
        lambda: small().groups(),
        lambda: tr.Report(pd.DataFrame({"a": [1]})).groups("a"),
        lambda: small().title(3),
        lambda: small().style(rows=True, bold=True),
    ],
)
def test_other_wrong_input(wrong):
    with pytest.raises(ValueError):
        wrong()


@pytest.mark.parametrize("color", ["red", "RED", "#f00", "#FF0000"])
def test_a_colour_in_each_way_of_writing(color):
    assert looks(small().style(color=color), "color")[0][0] == "#FF0000"


@pytest.mark.parametrize(
    ("text", "width"), [("漢字", 2000), ("e\u0301", 556), ("\u0e01", 556)]
)
def test_a_letter_outside_the_width_table_gets_a_near_width(text, width):
    assert em(text, "Arial") == width


def test_the_line_of_the_numbers_can_be_a_text_without_a_number():
    report = tr.Report(
        tr.data.demographics(), columns={"stat_label": "", "placebo": "Placebo"}
    )

    def label(**more):
        return report.show_n({"placebo": 86}, **more)._whole()[0].header[-1].cells[1]

    assert label(text="n (%)").plain == "Placebo\nn (%)"
    assert label(text="").plain == "Placebo"
    assert label().plain == "Placebo\nN=86"


def test_save_takes_one_report_without_a_list(tmp_path):
    report = tr.Report(tr.data.demographics(), columns=["stat_label", "placebo"]).title(
        "Alone"
    )
    tr.save(report, tmp_path / "a.html", tmp_path / "a.pdf", data=True)
    assert "Alone" in (tmp_path / "a.html").read_text("utf-8")
    names = sorted(path.name for path in tmp_path.iterdir())
    assert names == ["a.csv", "a.html", "a.pdf"]


@pytest.mark.parametrize("counts", [True, 86, [86, 84]])
def test_show_n_asks_for_the_number_of_each_column(counts):
    report = tr.Report(pd.DataFrame({"a": [1]}))
    with pytest.raises(tr.ReportError, match="number for each column"):
        report.show_n(counts)


@pytest.mark.parametrize("given", ["dark", {"font_size": 8}, object()])
def test_a_style_without_a_name_says_what_to_write(given: object) -> None:
    """People give the theme of a figure here."""
    report = tr.Report(pl.DataFrame({"n": [1]}))
    with pytest.raises(tr.ReportError, match=r"columns=.*plot\.theme"):
        report.style(given)  # type: ignore[misc]
