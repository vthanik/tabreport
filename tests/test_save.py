"""One file for each page value, and the steps of a list of reports."""

import io

import pandas as pd
import pytest
from PIL import Image
from readers import docx_rows, pdf_lines
from seen import notes, pages, table_of, titles

import tabreport as tr

EVENTS = pd.DataFrame(
    {
        "SEX": ["F", "F", "M"],
        "REGION": ["Asia", "Europe", "Asia"],
        "term": ["Rash", "Nausea", "Headache"],
        "n": ["1", "2", "3"],
    }
)


def events(**words):
    return tr.Report(EVENTS, row_labels="term", **words)


def names(folder):
    return sorted(path.name for path in folder.iterdir())


# ---- a file for each page value -----------------------------------------------


def test_one_file_for_each_value(tmp_path):
    report = events(pages="SEX").title("Events, {SEX}")
    assert report.save(tmp_path / "ae_{SEX}.docx", tmp_path / "all.docx") is report
    assert names(tmp_path) == ["ae_F.docx", "ae_M.docx", "all.docx"]

    def said(name):
        rows = docx_rows((tmp_path / name).read_bytes())
        return [row[0].strip() for row in rows if row[0].strip()]

    assert said("ae_F.docx") == ["Events, F", "Rash", "Nausea"]
    assert said("ae_M.docx") == ["Events, M", "Headache"]
    assert said("all.docx") == [*said("ae_F.docx"), *said("ae_M.docx")]


def test_one_file_for_some_of_the_page_columns(tmp_path):
    report = events(pages=["SEX", "REGION"]).cells(columns="term", width=3)
    report = report.page_header(right="{page} of {pages}")
    report.save(tmp_path / "{REGION}.pdf", tmp_path / "{SEX}-{REGION}.pdf")
    single = ["Asia.pdf", "Europe.pdf"]
    assert names(tmp_path) == [*single, "F-Asia.pdf", "F-Europe.pdf", "M-Asia.pdf"]
    asia = pdf_lines((tmp_path / "Asia.pdf").read_bytes())
    # The pages of a file are counted in that file.
    assert [page[:2] for page in asia] == [
        ["1 of 2", "SEX: F, REGION: Asia"],
        ["2 of 2", "SEX: M, REGION: Asia"],
    ]


def test_signs_that_no_file_name_can_have(tmp_path):
    data = EVENTS.assign(SEX=["a/b: c", "a/b: c", "M?"])
    tr.Report(data, pages="SEX").save(tmp_path / "{SEX}.rtf")
    assert names(tmp_path) == ["M_.rtf", "a_b_c.rtf"]


def test_two_values_for_the_same_file_stop(tmp_path):
    data = EVENTS.assign(SEX=["a/b", "a/b", "A:B"])
    with pytest.raises(tr.ReportError, match=r"'a/b'.*'A:B'.*both give the file"):
        tr.Report(data, pages="SEX").save(tmp_path / "{SEX}.rtf")
    assert names(tmp_path) == []


@pytest.mark.parametrize(
    ("words", "message"),
    [({}, r"pages='SEX'"), ({"pages": "REGION"}, "'REGION'")],
)
def test_a_name_with_a_column_that_is_no_page_column(tmp_path, words, message):
    with pytest.raises(tr.ReportError, match=r"\{SEX\} in the name.*" + message):
        events(**words).save(tmp_path / "{SEX}.rtf")


def test_a_list_with_a_file_for_each_value(tmp_path):
    first = events(pages="SEX").title("One")
    second = tr.Report(EVENTS[2:], pages="SEX").title("Two")
    tr.Report([first, second]).save(tmp_path / "{SEX}.pdf")
    found = {n: pdf_lines((tmp_path / f"{n}.pdf").read_bytes()) for n in "FM"}
    assert [page[0] for page in found["F"]] == ["One"]
    assert [page[0] for page in found["M"]] == ["One", "Two"]


def test_a_name_and_a_format_that_say_different_things_stop(tmp_path):
    with pytest.raises(tr.ReportError, match=r"'t\.pdf' says pdf, and format='docx'"):
        events().save(tmp_path / "t.pdf", format="docx")
    events().save(tmp_path / "t.PDF", tmp_path / "t_14.1", format="Pdf")
    assert names(tmp_path) == ["t.PDF", "t_14.1"]


def test_the_printed_values_beside_each_file(tmp_path):
    events(pages="SEX").save(tmp_path / "ae_{SEX}.rtf", data=True)
    assert names(tmp_path) == ["ae_F.csv", "ae_F.rtf", "ae_M.csv", "ae_M.rtf"]
    found = (tmp_path / "ae_M.csv").read_text("utf-8-sig")
    assert found.splitlines()[-1] == '"Headache","Asia","3"' and "Rash" not in found


def test_the_printed_values_in_a_file_of_your_choice(tmp_path):
    events().save(tmp_path / "t.docx", data=tmp_path / "check.parquet")
    found = pd.read_parquet(tmp_path / "check.parquet")
    assert found.iloc[:, 0].tolist() == ["Rash", "Nausea", "Headache"]
    with pytest.raises(tr.ReportError, match=r"'\.sas7bdat'.*\.csv"):
        events().save(tmp_path / "t.docx", data=tmp_path / "check.sas7bdat")


def test_dots_per_inch_of_a_picture(plot):
    def size(**words):
        out = io.BytesIO()
        events().save(out, format="png", **words)
        return Image.open(out).size

    assert size(dpi=600)[0] == pytest.approx(2 * size()[0], abs=2)
    for wrong in (0, -1, "300"):
        with pytest.raises(tr.ReportError, match="dpi="):
            size(dpi=wrong)


# ---- a list of reports ------------------------------------------------------


def test_the_pages_of_a_list_count_the_file(made):
    long = pd.DataFrame({"x": [f"row{i}" for i in range(60)]})
    report = tr.Report([events(), long, events(pages="SEX")])
    found = pdf_lines(made(report.page_header(right="Page {page} of {pages}"), "pdf"))
    assert len(found) == 5
    assert [page[0] for page in found] == [f"Page {i} of 5" for i in range(1, 6)]


def test_a_step_on_a_list_sets_what_a_report_did_not_set():
    own = events().title("Own").page(size="a4").cells(bold=True)
    report = tr.Report([own, EVENTS]).title("Same").page(size="letter", fontsize=8)
    first, second = pages(report.cells(bold=False, italic=True))
    assert [t.titles[0].text[0].text for t in (first, second)] == ["Own", "Same"]
    assert [t.page.size for t in (first, second)] == ["a4", "letter"]
    assert [t.page.font_size for t in (first, second)] == [8, 8]
    looks = [t.body[0].cells[0].look for t in (first, second)]
    assert [(look.bold, look.italic) for look in looks] == [(True, True), (False, True)]


def test_a_theme_of_a_list_lies_below_the_steps_of_its_reports():
    own = events().page(orientation="landscape")
    first, second = pages(tr.Report([own, EVENTS]).theme("journal"))
    assert {t.page.font for t in (first, second)} == {"Times New Roman"}
    assert [t.page.orientation for t in (first, second)] == ["landscape", "portrait"]


def test_a_note_of_a_list_stands_below_those_of_each_report():
    report = tr.Report([events().add_footnote("Own."), EVENTS]).add_footnote("All.")
    assert notes(report) == ["Own.", "All."]
    assert [len(t.notes) for t in pages(report)] == [2, 1]


def test_a_list_keeps_the_number_of_subjects_of_each_report():
    one = events(columns="n").column_headers({"n": "Drug"}, n={"Drug": 90})
    other = events(columns="n").column_headers({"n": "Drug"}, n={"Drug": 50})
    found = [t.header[0].cells[1].plain for t in pages(tr.Report([one, other]))]
    assert found == ["Drug\n(N=90)", "Drug\n(N=50)"]


def test_a_list_in_a_list():
    inner = tr.Report([events(), EVENTS]).title("Inner")
    report = tr.Report([inner, events()]).title("Outer")
    found = [t.titles[0].text[0].text for t in pages(report)]
    assert found == ["Inner", "Inner", "Outer"]


def test_a_list_of_dictionaries_is_one_table():
    report = tr.Report([{"term": "Rash", "n": 1}, {"term": "Itch", "n": 2}])
    assert len(pages(report)) == 1
    assert [row.cells[0].plain for row in table_of(report).body] == ["Rash", "Itch"]


def test_html_on_request():
    text = "<table><tr><th>n</th></tr><tr><td><b>90</b></td></tr></table>"
    report = tr.html(text).title("Table 1")
    assert titles(report) == ["Table 1"]
    (piece,) = table_of(report).body[-1].cells[0].text
    assert (piece.text, piece.look.bold) == ("90", True)
    with pytest.raises(tr.ReportError, match=r"tr\.html"):
        tr.Report(text)
    with pytest.raises(tr.ReportError, match="HTML as text"):
        tr.html(3)
