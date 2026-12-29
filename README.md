<div align="center">

<img src="https://vthanik.github.io/tabular-report/favicon.svg" alt="" width="96">

# tabular-report

_Tables and figures on real pages, from Python_

**[Website](https://vthanik.github.io/tabular-report/)** ·
**[Guide](https://vthanik.github.io/tabular-report/guide/start.html)** ·
**[Examples](https://vthanik.github.io/tabular-report/examples/)** ·
**[Reference](https://vthanik.github.io/tabular-report/reference/)**

</div>

**Give it a data frame or a finished `great_tables` table, and it makes the pages.** You
get PDF, Word and RTF files with titles and column headers on every page. The columns are
as wide as their text, and a group of rows can stay together on a page. It is made for
reports and journal articles, and above all for the tables of a clinical trial.

It does not need Word, LaTeX or a browser.

```sh
pip install "tabular-report[great-tables] @ git+https://github.com/vthanik/tabular-report"
```

The package is not on PyPI yet. It needs Python 3.11 or newer, and works with pandas,
Polars and PyArrow.

## One chain makes a table

The numbers are already in your data, one row for each row of the table. Each step then
adds one part.

```python
import tabular_report as tr

demo = tr.data.demographics()  # a small data frame that comes with the package

report = (
    tr.Report(
        demo,
        columns={
            "stat_label": "Statistic",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
        },
    )
    .title("Table 14.1.1", "Demographics", "Safety Population")
    .show_n({"placebo": 86, "drug_50": 96, "drug_100": 72})
    .groups("variable")
    .footnote("SD = standard deviation.")
)
report.save("demographics.pdf", "demographics.docx", "demographics.rtf")
```

<img src="https://vthanik.github.io/tabular-report/readme/demographics.png" width="760" alt="A page with the title Table 14.1.1, Demographics, Safety Population. Below it are the columns Placebo, Drug 50 and Drug 100 with N=86, N=96 and N=72, and the groups age, sex and race with indented rows.">

| Step | What it adds |
|---|---|
| `.title()` | the lines above the table |
| `.show_n()` | the number of subjects under a column label |
| `.groups()` | headings for groups of rows |
| `.spanners()` | headings over several columns |
| `.style()` | bold, colours, lines, widths, number formats, for the cells you name |
| `.footnote()` | notes, with or without a mark |
| `.split_by()` | one section for each value, for example each sex |
| `.page()` | paper, margins, font, page lines and page breaks |
| `.save()` | the files |

## Long tables

A table that is longer than a page is where most tools stop. Here every page has the
header again, and `keep_together` ends a page only between two groups.

```python
events = tr.data.adverse_events()

report = (
    tr.Report(
        events,
        columns={
            "term": "System Organ Class\n  Preferred Term",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
        },
    )
    .title("Table 14.3.2", "Adverse Events", "Safety Population")
    .show_n({"placebo": 86, "drug_50": 96, "drug_100": 72})
    .style(columns="term", indent_by="indent_level")
    .style(rows={"row_type": "soc"}, bold=True)
    .page(
        keep_together="soc",
        continuation="(continued)",
        page_header={"right": "Page {page} of {npages}"},
    )
    .footnote("A subject is counted once in each row.")
)
```

<img src="https://vthanik.github.io/tabular-report/readme/adverse-events.png" width="880" alt="The first two pages of an adverse event table, side by side. Both have the title, the column headers and the note. The second says continued, and page 2 at the top right.">

## A table from great_tables

[Great Tables](https://posit-dev.github.io/great-tables/) makes tables for the screen. Give
the finished table to `Report()`: its look stays, with fonts, colours and lines. You add the
page layout: paper size, margins, and lines at the top and bottom of each page.

```python
from great_tables import GT, loc, style
from great_tables.data import countrypops

most = countrypops.query("year == 2024").nlargest(5, "population")
table = (
    GT(most[["country_name", "country_code_3", "population"]])
    .tab_header("The five largest countries", "Population in 2024")
    .cols_label(country_name="Country", country_code_3="Code", population="People")
    .fmt_integer("population")
    .tab_style(style.fill("honeydew"), loc.body("population", rows=[0, 1]))
)

report = tr.Report(table).footnote("Source: World Bank.")
```

<img src="https://vthanik.github.io/tabular-report/readme/great-tables.png" width="420" alt="A small table of the five largest countries with their code and population. The two largest numbers have a light green background, as set in Great Tables.">

## Figures

`tr.figure()` puts a plot on the page, with the same titles, notes and page lines. It takes
plots from matplotlib, seaborn or plotnine. PNG and JPEG files work too.

```python
import matplotlib.pyplot as plt

plot, axes = plt.subplots(figsize=(8, 3.6))
axes.plot(["Baseline", "Week 8", "Week 16"], [75.7, 73.4, 72.4], marker="o")
axes.set_ylabel("Mean blood pressure (mmHg)")

report = tr.figure(plot).title("Figure 14.2.1", "Mean Diastolic Blood Pressure")
```

<img src="https://vthanik.github.io/tabular-report/readme/figure.png" width="620" alt="A line plot of the mean blood pressure at three visits, with the title Figure 14.2.1 above it.">

`tr.one_page([figure, table])` prints a figure and a table on the same page, with one title and one
set of notes. `tr.one_page([[figure, table]])` prints them beside each other.

`tr.save([first, second], "all.pdf")` puts several tables and figures in one file, with one
count of the pages.

## Notebooks and Quarto

End a cell with the report. Jupyter, marimo and Quarto show the table below the code, and nothing
has to be saved. A Quarto Word document gets a real Word table that you can edit.

## What you can save

| File | What is in it |
|---|---|
| `.pdf` | pages with the fonts inside |
| `.docx` | a real Word table, with repeated headers |
| `.rtf` | the same for programs that need RTF |
| `.html` | one long table for the screen |
| `.md` | plain Markdown, for a README or a chat |

## What it does not do

It does not calculate: counts and means must be in your data. It does not sort either. Word
breaks the pages of a Word file itself, so the breaks can stand in another place than in the
PDF. The other limits are on [one page](https://vthanik.github.io/tabular-report/guide/limits.html).

This is a first version, and names can still change until version 1.0. If a table comes out
wrong, [open an issue](https://github.com/vthanik/tabular-report/issues) with the smallest
data frame that shows it.

## Work on the package

```sh
git clone https://github.com/vthanik/tabular-report && cd tabular-report
uv sync --all-groups --all-extras
uv run pytest -n 6
uv run python tools/build_site.py   # then open site/_site/index.html
```

Building the site runs every example, the ones in this file too, and stops at the first
error.

MIT licence.
