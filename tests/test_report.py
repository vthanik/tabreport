"""The steps, their checks, and what a table looks like after them."""

import ast
import datetime as dt
import io
import pickle
import re
from pathlib import Path

import pandas as pd
import polars as pl
import pytest
from seen import column_headers, looks, notes, pages, table_of, texts, titles
from tables import demo

import tabreport as tr
from tabreport._formats import pdf_fonts
from tabreport._measure import em

SCORES = {
    "country": ["A", "B", "C"],
    "2022": [1, -2, 3],
    "2023": [4, None, 6],
    "2024": [None, 8, -9],
}


def small(**columns):
    return tr.Report(pd.DataFrame(columns or {"a": ["x", "y"], "n": [1, 2]}))


# ---- what is given ----------------------------------------------------------


def test_a_dictionary_picks_the_columns_their_order_and_labels():
    report = tr.Report(pd.DataFrame(SCORES), columns=["2023", "country"])
    report = report.column_headers({"2023": "Now", "country": "Land"})
    assert column_headers(report) == [["Now", "Land"]]
    assert texts(report)[0] == ["4", "A"]
    assert "not shown: 2022, 2024" in repr(report)


def test_wrong_names_say_what_was_meant():
    data = tr.data.demographics()
    with pytest.raises(ValueError, match="Did you mean 'placebo'"):
        tr.Report(data, row_labels="placbo")
    with pytest.raises(tr.ReportError, match="Did you mean 'placebo'"):
        repr(tr.Report(data, columns=["placbo"]).column_headers({"placbo": "Placebo"}))
    with pytest.raises(tr.ReportError, match="Known are: 'a'"):
        tr.Report(pd.DataFrame({"a": [1]}), row_groups="zzzz")


def test_one_column_has_one_use():
    data = pd.DataFrame({"a": [1], "b": [2]})
    with pytest.raises(tr.ReportError, match="'a' cannot be in row_labels= and in pa"):
        tr.Report(data, row_labels="a", pages="a")


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (pd.DataFrame(), "no columns"),
        ([1, 2], "takes"),
        (
            pd.DataFrame([[1, 2]], columns=pd.MultiIndex.from_tuples([(1, 2), (1, 3)])),
            "several levels",
        ),
        (pd.DataFrame({"a": [1]}, index=["row name"]), "reset_index"),
        (pd.DataFrame({"a": [1]}).rename_axis("id"), "reset_index"),
        (pd.DataFrame([[1, 2]], columns=["a", "a"]), "two columns"),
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
    assert looks(report.cells(rows={"a": "x"}, bold=True), "bold") == [[True]]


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
    dashes = tr.Report(data).cells(when="missing", text="-")
    assert texts(dashes) == [["-"], ["x"]]


def test_whole_numbers_beside_a_missing_value_stay_whole():
    assert texts(tr.Report(pd.DataFrame({"a": [1, None]}))) == [["1"], [""]]


def test_control_characters_are_removed_with_a_warning():
    with pytest.warns(tr.ReportWarning, match="column 'a'"):
        assert texts(small(a=["x\x07y"])) == [["xy"]]


def test_markdown_only_where_asked():
    report = small(a=["**b**"])
    assert texts(report) == [["**b**"]]
    marked = table_of(report.precision(tr.markdown, columns="a"))
    (piece,) = marked.body[0].cells[0].text
    assert (piece.text, piece.look.bold) == ("b", True)


def test_no_rows():
    report = tr.Report(pd.DataFrame({"a": [], "b": []}))
    assert texts(report) == [["No data"]]
    assert table_of(report).body[0].cells[0].columns == 2


# ---- titles and notes -------------------------------------------------------


def test_titles_replace_and_notes_add():
    report = small().title("one").title("two", "three")
    report = report.add_footnote("a").add_footnote("b", "c")
    assert titles(report) == ["two", "three"]
    assert notes(report) == ["a", "b", "c"]


def test_short_forms_stand_in_one_line_from_a_to_z():
    report = small().add_footnote({"SD": "standard deviation"})
    report = report.add_footnote("Safety.", {"CI": "confidence interval", "n": "count"})
    report = report.add_footnote("On a column.", columns="a")
    assert notes(report)[0] == "Safety."
    assert notes(report)[1].endswith("On a column.")
    assert notes(report)[2] == (
        "Abbreviations: CI, confidence interval; n, count; SD, standard deviation."
    )
    alone = small().add_footnote({"SD": "standard deviation"})
    assert notes(alone) == ["Abbreviation: SD, standard deviation."]
    with pytest.raises(tr.ReportError, match="no mark"):
        table_of(small().add_footnote({"SD": "x"}, columns="a"))


def test_braces():
    assert titles(small().title("{{x}}")) == ["{x}"]
    with pytest.raises(ValueError, match="write it twice"):
        table_of(small().title("{x}"))


def test_every_step_returns_a_new_report():
    first = small()
    before = table_of(first)
    first.title("t").cells(bold=True).page(fontsize=8).add_footnote("n")
    first.column_headers({"a": "A"}).borders("all").theme("journal")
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
        report = report.column_headers(columns=["b", "c"], n={"b": 254, "c": 86})
        report = report.theme("journal")
        return table_of(report).widths

    alone, table = widths(["x"]), widths(words)
    assert sum(table) == pytest.approx(6.5)
    assert table[1:] == pytest.approx(alone[1:])


def test_a_normal_range_stays_on_one_line_while_words_can_wrap():
    words = "Alkaline phosphatase of the liver and of the bones in serum " * 2
    row = {"test": words, "range": "21 - 169", "other": words}
    table = pages(tr.Report([row] * 3))[0]
    need = pages(tr.Report([{"range": "21 - 169"}]))[0].widths[0]
    assert table.widths[1] >= need - 0.01


def test_an_address_and_a_fraction_stay_in_one_piece():
    data = {
        "row": ["a", "b", "c", "d"],
        "ip": ["10.0.0.1", "1.2.3", "192.168.1.20", "127.0.0.1"],
        "n": ["1 (2.0)", "3/10 (30.0)", "12.5", "NE"],
    }
    rows = table_of(tr.Report(pd.DataFrame(data), row_labels="row")).body
    found = [[cell.plain.strip("\u00a0") for cell in row.cells] for row in rows]
    assert [ip for _, ip, _ in found] == data["ip"]
    assert found[1][2].split("\u00a0")[0] == "3/10"


def test_numbers_wrap_when_nothing_else_makes_the_table_fit():
    many = {f"c{i}": ["100 (100.0)"] for i in range(9)}
    report = small(**many).column_headers(n=dict.fromkeys(many, 100))
    report = report.page_breaks(column_groups=[list(many)]).theme("journal")
    assert sum(table_of(report).widths) == pytest.approx(6.5, abs=0.01)


def test_a_warning_when_it_cannot_fit():
    wide = small(a=["x " * 60], b=["y " * 60]).cells(columns=["a", "b"], wrap=False)
    with pytest.warns(tr.ReportWarning, match="wider than the page"):
        table_of(wide)


LINK = "https://example.org/" + "x" * 150 + ".rtf"


@pytest.mark.parametrize(
    "data",
    [
        {"file": [LINK, "short"], "n": ["1", "2"], "ok": ["yes", "no"]},
        {"id": ["1", "2"], "file": [LINK, "short"], "ok": ["yes", "no"]},
        {LINK: ["a", "b"], "n": ["1", "2"], "ok": ["yes", "no"]},
        {"a": ["v" * 300, "w"], "b": ["x" * 300, "y"], "c": ["1", "2"]},
    ],
)
def test_a_word_wider_than_the_page_breaks_and_no_column_is_lost(data):
    report = small(**data)  # A warning would be an error here.
    table = table_of(report)
    assert len(table.widths) == len(data)
    assert sum(table.widths) <= 9.0 + 1e-6
    names = ["".join(lines_of(report, name)) for name in data]
    assert names == [*data]


def test_a_word_that_is_repeated_on_each_page_leaves_room_for_the_others():
    data = {"file": ["y" * 118, "short"], "n": ["1", "2"], "label": ["yes", "no"]}
    for table in pages(small(**data)):
        assert sum(table.widths) <= 9.0 + 1e-6


def test_a_word_wider_than_the_page_breaks_in_html():
    html = small(file=[LINK, "short"], n=["1", "2"])._repr_html_()
    cells = re.findall(r'<td style="([^"]*)">([^<]*)', html)
    assert {text: "overflow-wrap:anywhere" in look for look, text in cells} == {
        LINK: True,
        "short": False,
        "1": False,
        "2": False,
    }


def lines_of(report, name):
    """The label of a column as a PDF breaks it."""
    from tabreport._formats.pdf_layout import lay_out

    table = table_of(report)
    at = report._ready()[0].says.shown.index(name)
    band = lay_out(table).head[-1]
    return ["".join(p.text for p in line.spans) for line in band.boxes[at].lines]


def test_the_line_breaks_of_a_label_say_how_wide_it_is():
    label = "Unique identifier/\nDay of the visit"
    report = small(day=["2026-04-07"], n=["1"])
    report = report.column_headers({"day": label, "n": "N"})
    assert lines_of(report, "day") == ["Unique identifier/", "Day of the visit"]
    # Then other columns wrap, not the label.
    long = pd.DataFrame({"day": ["1"], "a": ["many words " * 30], "b": ["more " * 50]})
    full = tr.Report(long).column_headers({"day": label, "a": "A", "b": "B"})
    assert lines_of(full, "day") == ["Unique identifier/", "Day of the visit"]
    assert sum(table_of(full).widths) == pytest.approx(9.0)


def test_numbers_stay_whole_where_the_labels_cannot():
    label = "A line of a label that is wide/\nand one more"
    data = pd.DataFrame({f"t{i}": ["some words " * 9] for i in range(5)})
    data["n"] = ["199 (78.3)"]
    report = tr.Report(data)
    same = {name: f"{label} {name}" for name in data}
    report = report.column_headers(same | {"n": "N"})
    report = report.cells(columns="n", align="center")
    report = report.column_headers(columns="n", n={"N": 254})
    table = table_of(report)
    assert sum(table.widths) == pytest.approx(9.0)
    need = (em("199 (78.3)", "Courier New") * 9 / 1000 + 10.8) / 72
    assert table.widths[-1] >= need - 1e-9
    assert len(lines_of(report, "t0")) > 2


def test_a_long_label_takes_free_room():
    label = "First day on which the subject felt well again"
    data = pd.DataFrame({"day": ["2026-04-07"], "n": ["1"], "c": ["x"]})
    report = tr.Report(data).column_headers({"day": label, "n": "N", "c": "C"})
    assert len(lines_of(report, "day")) == 2
    # With less room there are more lines, but no wrapped text.
    data["c"] = ["x" * 75]
    less = table_of(tr.Report(data).column_headers({"day": label, "n": "N", "c": "C"}))
    alone = table_of(tr.Report(data[["c"]])).widths[0]
    assert sum(less.widths) <= 9.0 and less.widths[2] >= alone - 1 / 72
    # Also if other text must wrap for it, it has no more than four.
    data["c"] = ["many words " * 30]
    full = tr.Report(data).column_headers({"day": label, "n": "N", "c": "C"})
    assert len(lines_of(full, "day")) == 4
    # A short label does not make its column wider than the text.
    short = tr.Report(data).column_headers({"day": "Day", "n": "N", "c": "C"})
    assert table_of(short).widths[0] < 1.1


def test_the_line_of_the_numbers_never_breaks():
    data = pd.DataFrame({"a": ["x"], "n": ["1"]})
    report = tr.Report(data).column_headers({"a": "", "n": "Drug"})
    report = report.column_headers(columns="n", n={"Drug": 1234}, n_text="(N = {n})")
    assert lines_of(report, "n") == ["Drug", "(N = 1234)"]


@pytest.mark.parametrize("full", [True, False])
def test_a_time_stays_beside_its_date(full):
    stamp = "2026-04-07 13:05"
    data = pd.DataFrame(
        {"start": [stamp], "stop": [f"Recovered/\n{stamp}"], "t": ["some words " * 9]}
    )
    report = tr.Report(data).page(align="center", **({"width": "100%"} if full else {}))
    widths = table_of(report).widths
    need = (em(stamp, "Courier New") * 9 / 1000 + 10.8) / 72
    assert sum(widths) == pytest.approx(9.0)
    assert min(widths[:2]) >= need - 1e-9
    # Only if nothing else helps, it breaks.
    many = pd.DataFrame({f"c{i}": [stamp] for i in range(8)})
    assert sum(table_of(tr.Report(many)).widths) == pytest.approx(9.0)


def test_widths_you_set():
    table = table_of(
        small().cells(columns="a", width="50%").cells(columns="n", width=1)
    )
    assert table.widths == (4.5, 1)


def test_page_changes_only_what_it_names():
    report = small().page(margins=0.5).page(fontsize=8, size="a4")
    page = table_of(report).page
    assert (page.font, page.font_size, page.margins) == (
        "Courier New",
        8.0,
        (0.5,) * 4,
    )
    for wrong in (
        {"size": "a3"},
        {"margins": 6},
        {"fontsize": 0},
        {"margins": (1, 2)},
        {"orientation": "up"},
    ):
        with pytest.raises(ValueError):
            table_of(small().page(**wrong))


# ---- pipe and save ----------------------------------------------------------


def test_pipe():
    assert "t" in repr(small().pipe(lambda r, t: r.title(t), "t"))
    with pytest.raises(ValueError, match="returns nothing"):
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
    with pytest.raises(ValueError, match=r"\.md, \.tex or \.png"):
        small().save(tmp_path / "a.xls")
    with pytest.raises(ValueError, match="name of a file"):
        small().save()
    assert list(tmp_path.iterdir()) == []


def test_an_error_leaves_the_old_files(tmp_path, monkeypatch, no_faces):
    old = tmp_path / "a.rtf"
    old.write_text("old")
    monkeypatch.setattr(pdf_fonts, "_folders", lambda: iter([]))
    monkeypatch.setattr(pdf_fonts, "installed", lambda font: None)
    with pytest.raises(tr.ReportError):
        small().save(old, tmp_path / "a.pdf")
    assert old.read_text() == "old"
    assert [p.name for p in tmp_path.iterdir()] == ["a.rtf"]


def test_a_file_that_cannot_be_replaced_is_named(tmp_path):
    (tmp_path / "b.rtf").mkdir()
    with pytest.raises(tr.ReportError, match=r"Not saved: .*b\.rtf.*No file was"):
        small().save(tmp_path / "a.rtf", tmp_path / "b.rtf")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["b.rtf"]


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

        def __tabreport__(self):
            return {"data": plot, "add_footnote": "Source: ADTTE.", "alt": "A line"}

    report = tr.Report(Result()).title("Figure 1")
    again = pickle.loads(pickle.dumps(report))
    assert again.frame.equals(Result.frame)
    page, was = table_of(again), table_of(report)
    assert (page.titles, page.notes) == (was.titles, was.notes)
    image, first = (one.body[0].cells[0].text[0].image for one in (page, was))
    assert (image.alt, image.width, image.height) == ("A line", *image_of(first))
    assert image_size(image.data) == (1200, 600)  # 4 x 2 inches with 300 dots each.


def image_of(image):
    return image.width, image.height


# ---- how the package is built -----------------------------------------------


def test_writers_know_only_the_finished_table():
    folder = Path(tr.__file__).parent / "_formats"
    allowed = {"_model", "_measure", "_errors", "_text", "", "pdf_fonts", "pdf_layout"}
    allowed |= {"html_headers", "html_pages", "pdf", "word_pages"}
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
        lambda: small().column_headers({}),
        lambda: small().column_headers({"a": 1}),
        lambda: small().column_headers(["a"]),
        lambda: small().title(3),
        lambda: small().cells(rows=True, bold=True),
    ],
)
def test_other_wrong_input(wrong):
    with pytest.raises(ValueError):
        wrong()


@pytest.mark.parametrize("color", ["red", "RED", "#f00", "#FF0000"])
def test_a_colour_in_each_way_of_writing(color):
    assert looks(small().cells(color=color), "color")[0][0] == "#FF0000"


@pytest.mark.parametrize(
    ("text", "width"), [("漢字", 2000), ("e\u0301", 556), ("\u0e01", 556)]
)
def test_a_letter_outside_the_width_table_gets_a_near_width(text, width):
    assert em(text, "Arial") == width


def test_a_name_above_the_number_of_subjects_stays_on_one_line_if_there_is_room():
    report = small(low=["1 (1.0)"], high=["0"]).column_headers(
        {"low": "Low Dose", "high": "High Dose"}, n={"Low Dose": 96, "High Dose": 72}
    )
    assert lines_of(report, "low") == ["Low Dose", "(N=96)"]
    assert lines_of(report, "high") == ["High Dose", "(N=72)"]
    names = {f"c{i}": f"Treatment number {i} of the trial" for i in range(9)}
    many = small(**{name: ["1"] for name in names})
    many = many.column_headers(names, n=dict.fromkeys(names.values(), 5))
    assert len(lines_of(many, "c0")) > 2  # no room: the names wrap as before
    assert sum(table_of(many).widths) <= 9.0 + 1e-6


def test_the_level_of_an_interval_stays_beside_ci():
    label = "Mean ratio (90% CI)"
    report = small(ratio=["1.07 (1.01, 1.14)"]).column_headers({"ratio": label})
    found = [line.replace("\u00a0", " ") for line in lines_of(report, "ratio")]
    assert found == ["Mean ratio", "(90% CI)"]


def test_texts_change_a_note_or_take_it_away():
    report = small(a=["1"]).add_footnote("Each subject counts once.", "Second.")
    new = {"Each subject counts once.": "Each injection counts once."}

    def notes(one):
        return ["".join(p.text for p in line.text) for line in table_of(one).notes]

    assert notes(report.replace_text(new)) == ["Each injection counts once.", "Second."]
    assert notes(report.replace_text({"Second.": ""})) == ["Each subject counts once."]
    with pytest.raises(tr.ReportError, match="no cell, name or note"):
        table_of(report.replace_text({"Third.": "x"}))
