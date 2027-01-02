"""A table as LaTeX, for an article."""

import shutil
import subprocess
import warnings

import pandas as pd
import pytest

import tabreport as tr

DATA = pd.DataFrame(
    {
        "term": ["Change", "Mean (SD)", "ECOG ≥2, n (%)"],
        "level": [0, 1, 0],
        "drug": ["", "−1.5 (2.0)", "7 (13.2)"],
        "placebo": ["", "0.3 (1.9)", "9 (16.4)"],
    }
)
ARTICLE = r"""\documentclass{article}
\usepackage{booktabs, caption}
\begin{document}
\input{table.tex}
\end{document}
"""


def table():
    return (
        tr.Report(DATA, row_labels="term", indent="level")
        .column_headers({"drug": "Drug\n(N=53)", "placebo": "Placebo\n(N=55)"})
        .title("Table 1", "Change & risk, 5% α_1")
        .add_footnote("SD: standard deviation; Δ: change; 10 µg × 2.")
    )


def written(report, tmp_path):
    report.save(tmp_path / "table.tex")
    return (tmp_path / "table.tex").read_text(encoding="utf-8")


def test_a_table_is_a_part_of_an_article(tmp_path):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        text = written(table(), tmp_path)
    assert "documentclass" not in text
    assert r"\hspace*{1em}Mean (SD) & $-$1.5 (2.0) & 0.3 (1.9)" in text
    assert r"ECOG $\geq$2, n (\%)" in text
    assert r"Change \& risk, 5\% $\alpha$\_1" in text
    assert r"Drug \\ (N=53)" in text
    assert "|" not in text  # three horizontal lines, none down


def test_the_paper_is_that_of_the_article(tmp_path):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        written(table().page(orientation="landscape").theme("journal"), tmp_path)


def test_size_and_width_are_those_of_the_article(tmp_path):
    text = written(table(), tmp_path)
    for fixed in ("fontsize", r"{\linewidth}", "large", "tabular*"):
        assert fixed not in text
    assert r"\begin{tabular}{@{}lcc@{}}" in text
    assert r"\dimen0=\wd8 " in text  # as wide as the table


def test_only_the_number_of_a_journal_title_is_bold(tmp_path):
    journal = table().theme("journal")
    assert r"\textbf{Table 1. }Change \& risk" in written(journal, tmp_path)
    assert r"\textbf" not in written(table(), tmp_path)
    page = journal.to_gt().as_raw_html()
    assert "<b>Table 1. </b>Change &amp; risk" in page


def test_brackets_line_up_in_a_journal(tmp_path):
    data = pd.DataFrame({"row": ["a", "b"], "x": ["22.9 (5.0)", "1016 (47.8)"]})
    report = tr.Report(data, row_labels="row").theme("journal")
    text = written(report, tmp_path)
    assert r"a & ~22.9 (5.0)\phantom{0} \\" in text
    assert r"b & 1016 (47.8) \\" in text
    assert r"{@{}lc@{}}" in text


def test_what_is_lost_is_said(tmp_path):
    report = table().cells(rows="Change", color="red")
    with pytest.warns(tr.ReportWarning, match=r"\.tex.*colours"):
        written(report, tmp_path)


def test_bold_cells_and_names_of_sections_are_bold(tmp_path):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        text = written(table().cells(rows="Change", bold=True), tmp_path)
        assert r"\textbf{Change}" in text
        data = DATA.assign(visit=["Week 1", "Week 1", "Week 2"])
        report = tr.Report(data, row_labels="term", row_groups="visit")
        assert r"{\textbf{Week 1}}" in written(report, tmp_path)
        plain = written(report.row_groups(bold=False), tmp_path)
    assert "textbf" not in plain and "{Week 1}" in plain


def test_several_tables_stand_below_each_other(tmp_path):
    text = written(tr.Report([table(), table()]), tmp_path)
    assert text.count(r"\begin{table}") == text.count(r"\end{table}") == 2


def test_sections_and_a_second_row_of_labels_have_no_line_down(tmp_path):
    data = DATA.assign(visit=["Week 1", "Week 1", "Week 2"])
    report = tr.Report(data, row_labels="term", indent="level", row_groups="visit")
    report = report.column_headers(
        {"Treatment": {"drug": "Drug", "placebo": "Placebo"}}
    )
    text = written(report, tmp_path)
    assert "Week 2" in text
    assert "Treatment" in text
    assert "|" not in text


def test_a_figure_is_no_latex(tmp_path):
    plt = pytest.importorskip("matplotlib.pyplot")
    figure = plt.figure()
    with pytest.raises(tr.ReportError, match="includegraphics"):
        tr.Report(figure).save(tmp_path / "figure.tex")
    plt.close(figure)


def with_sections():
    data = DATA.assign(visit=["Week 1", "Week 1", "Week 2"], drug=["[a] x", "1", "*2"])
    data["term"] = ["[a] first", "* second", "[1, 2)"]
    return tr.Report(data, row_labels="term", row_groups="visit").theme("journal")


def too_wide():
    columns = {f"c{i}": ["some long text here"] for i in range(9)}
    data = pd.DataFrame({"row": ["a"], **columns})
    return tr.Report(data, row_labels="row").title("Table 1", "A long title " * 20)


def odd_ends():
    texts = ["5 (2.1)", "65 (12, 14)", "5 (2.1)"]
    data = pd.DataFrame({"row": ["[a] first", "* second", "[1, 2)"], "x": texts})
    return tr.Report(data, row_labels="row").theme("journal")


def with_marks():
    data = DATA.assign(visit=["Week 1", "Week 1", "Week 2"])
    data["drug"] = ["12 (3.0)^ab^", "1", "2"]
    report = tr.Report(
        data, row_labels="term", row_groups="visit", columns=["drug", "placebo"]
    ).theme("journal")
    report = report.precision(tr.markdown, columns="drug")
    labels = {"Arm": {"drug": "Drug\n(N=53)", "placebo": "Placebo"}}
    report = report.column_headers(labels).title("Table 1", tr.markdown("m^-2^"))
    return (
        report.add_footnote("In a label.", columns="drug")
        .add_footnote("In two.", columns=["drug", "placebo"])
        .add_footnote("Above two.", columns="Arm")
        .add_footnote("In a section.", rows="Week 2")
        .add_footnote("In a row.", rows="Mean (SD)")
        .add_footnote("In a cell.", rows="Mean (SD)", columns="placebo")
    )


@pytest.mark.skipif(shutil.which("pdflatex") is None, reason="needs pdflatex")
@pytest.mark.parametrize("make", [table, with_sections, with_marks, odd_ends, too_wide])
def test_an_article_with_the_table_compiles(make, tmp_path):
    written(make(), tmp_path)
    (tmp_path / "article.tex").write_text(ARTICLE, encoding="utf-8")
    done = subprocess.run(
        ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "article.tex"],
        cwd=tmp_path, capture_output=True, text=True, errors="replace",
    )  # fmt: skip
    assert done.returncode == 0, done.stdout[-1500:]
    # LaTeX says it if the table is wider than the page, and only then.
    assert ("Overfull" in done.stdout) == (make is too_wide)


def test_lines_of_labels_and_titles_stay_lines(tmp_path):
    labels = {"Study\ntreatment": {"drug": "Drug\n(N=53)", "placebo": "Placebo"}}
    report = table().title("Table 1", "Two", "Three").row_labels(header="Row\nlabel")
    text = written(report.column_headers(labels), tmp_path)
    assert r"{Two \\ Three}" in text
    one = r"\begin{tabular}[b]{@{}c@{}}%s\end{tabular}"
    assert one % r"Drug \\ (N=53)" in text
    assert one % r"Study \\ treatment" in text
    assert r"\begin{tabular}[b]{@{}l@{}}Row \\ label\end{tabular}" in text


def test_title_and_notes_are_never_wider_than_the_article(tmp_path):
    assert r"\ifdim\dimen0>\linewidth \dimen0=\linewidth\fi" in written(
        table(), tmp_path
    )


def test_signs_that_latex_has_no_letter_for(tmp_path):
    data = pd.DataFrame({"t": ["SpO₂ | 10⁻⁵ ∑ ⩾ ● ∈ 5′"], "v": ["β\N{FIGURE SPACE}1"]})
    text = written(tr.Report(data, row_labels="t"), tmp_path)
    assert (
        r"SpO$_{2}$ \textbar{} 10$^{-}$$^{5}$ $\sum$ $\geq$ $\bullet$ $\in$ 5$'$"
        in text
    )
    assert r"$\beta$\phantom{0}1" in text


def test_a_sign_that_latex_stops_at_is_named(tmp_path):
    data = pd.DataFrame({"t": ["日本, Élan, naïve – “x” †"], "v": ["Dąb ✓"]})
    with pytest.warns(tr.ReportWarning, match=r"'ą', '✓', '日', '本'.*T1"):
        written(tr.Report(data, row_labels="t"), tmp_path)


def test_the_last_note_ends_without_a_new_line(tmp_path):
    text = written(table().add_footnote("Last."), tmp_path)
    assert "Last.\n\\end{minipage}" in text


def test_marks_and_raised_words_are_raised_by_latex(tmp_path):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        text = written(with_marks(), tmp_path)
    for words in (
        *("m{-2}", "12 (3.0){ab}", "Arm{a}", r"(N=53){b,c}", "Placebo{c}"),
        *("Mean (SD){d}", "0.3 (1.9){e}", "Week 2{f}", "{a} Above two.", "{f} In a "),
    ):
        assert words.replace("{", r"\textsuperscript{") in text, words


def test_a_cell_of_latex_begins_and_ends_as_it_was_written(tmp_path):
    lines = written(odd_ends(), tmp_path).splitlines()
    # LaTeX would take [1, 2) for a height, and drop the room at the end of a cell.
    assert r"{}[1, 2) & \phantom{0}5 (2.1)\phantom{0}\phantom{0}\phantom{.} \\" in lines
    assert r"{}* second & 65 (12, 14) \\" in lines


def pages_of_one(*title, n=None):
    data = pd.DataFrame(
        {
            "SEX": ["F", "F", "M"],
            "row": ["Age", "Weight", "Age"],
            "drug": ["61 (9)", "70 (11)", "65 (8)"],
        }
    )
    report = tr.Report(data, row_labels="row", pages="SEX").title("Table 3", *title)
    return report.column_headers({"drug": "Drug"}, n=n)


def test_pages_with_their_own_title_are_tables_of_their_own(tmp_path):
    report = pages_of_one("Women and men: {SEX}").add_footnote("Once.", rows="Weight")
    report = report.add_footnote("In both.", columns="drug")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        text = written(report.theme("journal"), tmp_path)
    women, men = text.split("\\end{table}\n\n")
    assert "men: F" in women and "61 (9)" in women and "65 (8)" not in women
    assert "men: M" in men and "65 (8)" in men and "61 (9)" not in men
    assert "Once." in women and "Once." not in men
    assert text.count("In both.") == 2


def test_pages_with_their_own_note_are_tables_of_their_own(tmp_path):
    text = written(pages_of_one().add_footnote("Only {SEX}."), tmp_path)
    assert text.count(r"\begin{table}") == 2 and "Only M." in text


def test_pages_with_their_own_numbers_of_subjects_keep_them(tmp_path):
    report = pages_of_one(n={("F", "Drug"): 53, ("M", "Drug"): 33})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        text = written(report, tmp_path)
    women, men = text.split("\\end{table}\n\n")
    assert "SEX: F" in women and "N=53" in women
    assert "SEX: M" in men and "N=33" in men


def test_pages_that_differ_only_in_their_rows_stay_one_table(tmp_path):
    text = written(pages_of_one("By sex"), tmp_path)
    assert text.count(r"\begin{table}") == 1
    assert "SEX: F" in text and "SEX: M" in text
