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
        .column_headings({"drug": "Drug\n(N=53)", "placebo": "Placebo\n(N=55)"})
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
    assert "Drug (N=53)" in text
    assert "|" not in text  # three horizontal lines, none down


def test_the_paper_is_that_of_the_article(tmp_path):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        written(table().page(orientation="landscape").theme("journal"), tmp_path)


def test_size_and_width_are_those_of_the_article(tmp_path):
    text = written(table(), tmp_path)
    for fixed in ("fontsize", "linewidth", "large", "tabular*"):
        assert fixed not in text
    assert r"\begin{tabular}{@{}lcc@{}}" in text
    assert r"\begin{minipage}{\wd8}" in text  # as wide as the table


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
    report = table().cells(rows="Change", bold=True)
    with pytest.warns(tr.ReportWarning, match=r"\.tex.*bold"):
        written(report, tmp_path)


def test_several_tables_stand_below_each_other(tmp_path):
    text = written(tr.Report([table(), table()]), tmp_path)
    assert text.count(r"\begin{table}") == text.count(r"\end{table}") == 2


def test_sections_and_a_second_row_of_headings_have_no_line_down(tmp_path):
    data = DATA.assign(visit=["Week 1", "Week 1", "Week 2"])
    report = tr.Report(data, row_labels="term", indent="level", sections="visit")
    report = report.column_headings(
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


@pytest.mark.skipif(shutil.which("pdflatex") is None, reason="needs pdflatex")
def test_an_article_with_the_table_compiles(tmp_path):
    written(table(), tmp_path)
    (tmp_path / "article.tex").write_text(ARTICLE, encoding="utf-8")
    done = subprocess.run(
        ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "article.tex"],
        cwd=tmp_path, capture_output=True, text=True, errors="replace",
    )  # fmt: skip
    assert done.returncode == 0, done.stdout[-1500:]
