"""The printed values as a data frame, and the file with them beside the table."""

import csv
import io
import json

import pandas as pd
import polars as pl
import pyarrow.parquet as pq
import pytest
from examples import EXAMPLES
from great_tables import GT, html, loc, md
from readers import docx_rows
from seen import Told, pages
from tables import SAFETY, by_sex, demo, spans
from test_html import words

import tabreport as tr

LAB = {
    "test": ["Sodium", "Sodium", "Albumin"],
    "stat": ["Mean", "SD", "Mean"],
    "n": [139.25, None, 4.0],
    "code": ["1-2", "001", 'say "x"\nand y'],
    "order": [1, 2, 3],
}


def rows(frame):
    """Of any library, as lists."""
    if isinstance(frame, pl.DataFrame):
        return [list(row) for row in frame.rows()]
    return frame.to_numpy().tolist()


def lab(frame=pd.DataFrame):
    return (
        tr.Report(
            frame(LAB), row_labels="stat", row_groups="test", columns=["code", "n"]
        )
        .title("Table 1")
        .column_headers({"code": "Code", "n": "Placebo\nMean"})
        .row_labels(header="Statistic")
        .precision(".1f", columns="n")
        .cells(columns="n", when="missing", text="NE")
        .add_footnote("A note.", rows={"stat": "SD"}, columns="n")
        .add_footnote("Another.", columns="n")
    )


@pytest.mark.parametrize("library", [pd.DataFrame, pl.DataFrame])
def test_the_frame_holds_what_is_printed(library):
    got = lab(library).frame
    assert isinstance(got, library)
    assert list(got.columns) == ["Statistic", "Code", "Placebo Mean"]
    assert rows(got) == [
        ["Sodium", "", ""],
        ["Mean", "1-2", "139.3"],
        ["SD", "001", "NE"],
        ["Albumin", "", ""],
        ["Mean", 'say "x" and y', "4.0"],
    ]


def test_numbers_have_no_spaces_that_line_them_up():
    got = demo().frame
    assert "6 (6.3)" in list(got["Drug 50 (N=96)"])
    assert not any("\u00a0" in cell for row in rows(got) for cell in row)


def test_the_upper_labels_stand_before_the_lower_ones():
    assert list(spans().frame.columns) == [
        "Statistic",
        *("Treatment | Placebo (N=86)", "Treatment | Active drug | 50 mg (N=96)"),
        *("Treatment | Active drug | 100 mg (N=72)", "Total (N=254)"),
    ]


def test_labels_that_are_the_same_get_a_number():
    data = pd.DataFrame({"a": ["1"], "b": ["2"], "c": ["3"], "d": ["4"]})
    report = tr.Report(data).column_headers({"a": "", "b": "", "c": " (2)", "d": ""})
    assert len({*report.frame.columns}) == 4


def test_a_page_is_a_row_as_a_section_is():
    got = by_sex().frame
    # The numbers of subjects are not the same on both pages.
    names = ["Statistic", "Placebo", "Drug 50", "Drug 100", "Total"]
    assert list(got.columns) == names
    first = [row[0] for row in rows(got)]
    assert first[:3] == ["Sex: F", "Baseline", "n"]
    assert first.count("Sex: M") == 1


def test_no_rows_give_an_empty_frame():
    for library in (pd.DataFrame, pl.DataFrame):
        got = tr.Report(library({"a": ["x"], "b": ["y"]}).head(0)).frame
        assert (list(got.columns), len(got)) == (["a", "b"], 0)


def test_page_breaks_change_nothing():
    report = demo()
    paged = report.page_breaks(
        column_groups=[["placebo", "drug_50"], ["drug_100", "Total"]]
    )
    assert rows(paged.frame) == rows(report.frame)
    assert list(paged.frame.columns) == list(report.frame.columns)


@pytest.mark.parametrize("name", EXAMPLES)
def test_the_frame_has_the_rows_of_the_word_file(name):
    report = EXAMPLES[name]()
    if any(table.panel for table in pages(report)):
        pytest.skip("Word prints its columns on several pages.")
    raw = io.BytesIO()
    report.save(raw, format="docx")
    count = len(report.frame.columns)

    def cells(row):
        # python-docx gives a merged cell once for each column. The label of a page can
        # cover more columns than the table has.
        merged = len(row) > 1 and len(set(row)) == 1
        return [row[0].strip()] + [""] * (count - 1) if merged else row

    want = iter(words(map(cells, docx_rows(raw.getvalue()))))
    # The row of a page also has its numbers of subjects, which Word has in the header.
    rows = report.frame.to_numpy().tolist()
    rows = [r[:1] + [""] * (len(r) - 1) if "(N=" in str(r[1:]) else r for r in rows]
    got = words(rows)
    if not report._ready()[0].says.marked:
        assert all(row in want for row in got)
    assert got or name == "no-data"


@pytest.mark.parametrize("library", [pd.DataFrame, pl.DataFrame])
def test_the_frame_of_a_great_tables_table(library):
    data = library(
        {
            "soc": ["Skin", "Skin", "Eye"],
            "term": ["Rash", "Itch", "Pain"],
            "p": ["6 (\u20076.3)", "10 (10.4)", "0"],
            "q": [1.25, 2.0, None],
        }
    )
    table = (
        GT(data, rowname_col="term", groupname_col="soc")
        .tab_header("A title", "Below it")
        .tab_spanner("Active", ["p", "q"])
        .cols_label(p=md("Drug<br>50"), q=html("Mean"))
        .fmt_number("q", decimals=1)
        .sub_missing(missing_text="NE")
        .tab_stub_indent(["Itch"], 2)
        .tab_footnote("A note.", loc.body("p", [0]))
        .tab_footnote("A note.", loc.column_labels("q"))
        .tab_source_note("The source.")
    )
    got = tr.Report(table).add_footnote("One more.").frame
    assert isinstance(got, library)
    assert list(got.columns) == ["", "Active | Drug 50", "Active | Mean"]
    assert rows(got) == [
        ["Skin", "", ""],
        ["Rash", "6 (6.3)", "1.2"],
        ["Itch", "10 (10.4)", "2.0"],
        ["Eye", "", ""],
        ["Pain", "0", "NE"],
    ]


# ---- files ------------------------------------------------------------------


def test_the_csv_file_beside_the_table(tmp_path):
    lab().save(tmp_path / "t.1.rtf", tmp_path / "t.1.docx", data=True)
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "t.1.csv",
        "t.1.docx",
        "t.1.rtf",
    ]
    raw = (tmp_path / "t.1.csv").read_bytes()
    assert raw.startswith(b'\xef\xbb\xbf"Statistic","Code","Placebo Mean"\n')
    assert b'"Mean","1-2","139.3"\n"SD","001","NE"\n' in raw
    read = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    assert read[1:] == rows(lab().frame)


def test_without_data_no_file_is_added(tmp_path):
    lab().save(tmp_path / "t.rtf")
    assert [p.name for p in tmp_path.iterdir()] == ["t.rtf"]


def test_a_name_without_a_known_ending_keeps_all_of_it(tmp_path):
    lab().save(tmp_path / "t_14.1", format="rtf", data=True)
    assert (tmp_path / "t_14.1.csv").exists()


@pytest.mark.parametrize("library", [pd.DataFrame, pl.DataFrame])
def test_another_place_and_kind(tmp_path, library):
    (tmp_path / "qc").mkdir()
    report, want = lab(library), rows(lab().frame)
    for kind in ("csv", "json", "parquet"):
        report.save(tmp_path / "t.md", data=tmp_path / f"qc/t.{kind}")
    assert not (tmp_path / "t.csv").exists()
    read = json.loads((tmp_path / "qc/t.json").read_text("utf-8"))
    assert [list(row.values()) for row in read] == want
    assert list(read[0]) == ["Statistic", "Code", "Placebo Mean"]
    table = pq.read_table(tmp_path / "qc/t.parquet").to_pylist()
    assert [list(row.values()) for row in table] == want


def test_the_file_in_memory_needs_a_name_for_the_data(tmp_path):
    with pytest.raises(tr.ReportError, match=r"data='table.csv'"):
        lab().save(io.BytesIO(), format="rtf", data=True)
    lab().save(io.BytesIO(), format="rtf", data=tmp_path / "t.csv")
    assert (tmp_path / "t.csv").exists()


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ("t.xlsx", "ending '.xlsx'.*.csv, .parquet or .json"),
        ("no/t.csv", "folder .*no.* does not exist"),
        (5, "data= is True"),
    ],
)
def test_data_that_cannot_be_written(tmp_path, monkeypatch, data, message):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(tr.ReportError, match=message):
        lab().save("t.rtf", data=data)
    assert not list(tmp_path.iterdir())


def test_parquet_without_pyarrow_says_what_to_install(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise ImportError("no engine")

    monkeypatch.setattr(pd.DataFrame, "to_parquet", fail)
    with pytest.raises(tr.ReportError, match="pip install pyarrow"):
        lab().save(tmp_path / "t.rtf", data=tmp_path / "t.parquet")
    assert not list(tmp_path.iterdir())


def test_a_figure_has_no_values(plot, tmp_path):
    report = tr.Report(plot)
    with pytest.raises(tr.ReportError, match="figure has no printed values"):
        report.save(tmp_path / "f.pdf", data=True)
    with pytest.raises(tr.ReportError, match="figure has no printed values"):
        _ = report.frame
    assert not list(tmp_path.iterdir())


def test_the_numbers_behind_a_figure(plot, tmp_path):
    result = Told(plot)
    del result.said["data"]
    result.figure = plot
    result.frame = pd.DataFrame(
        {"arm": ["001", None], "mean": [75.5, 5.397605346934028e-79], "n": [86, 96]}
    )
    report = tr.Report(result).title("Figure 1")
    assert report.frame is result.frame
    report.save(tmp_path / "f.png.pdf", data=True)
    text = (tmp_path / "f.png.csv").read_text("utf-8-sig")
    assert text == '"arm","mean","n"\n"001",75.5,86\n,0,96\n'
    result.frame = "no frame"
    with pytest.raises(tr.ReportError, match=r"frame.*is not a data frame"):
        report.save(tmp_path / "f.pdf", data=True)


def test_one_file_for_each_table(plot, tmp_path):
    tables = tr.Report([lab(), plot, demo()])
    tables.save(tmp_path / "all.docx", tmp_path / "all.md", data=True)
    names = sorted(p.name for p in tmp_path.iterdir())
    # The figure is number 2, and has no values.
    assert names == ["all-1.csv", "all-3.csv", "all.docx", "all.md"]
    assert '"Placebo Mean"' in (tmp_path / "all-1.csv").read_text("utf-8-sig")
    assert f'"Placebo (N={SAFETY["Placebo"]})"' in (tmp_path / "all-3.csv").read_text(
        "utf-8-sig"
    )
    two = tr.Report([lab(), demo()])
    two.save(tmp_path / "two.md", data=tmp_path / "qc.json")
    assert (tmp_path / "qc-1.json").exists() and (tmp_path / "qc-2.json").exists()
    with pytest.raises(tr.ReportError, match="figure has no printed values"):
        tr.Report([plot, plot]).save(tmp_path / "f.pdf", data=True)
