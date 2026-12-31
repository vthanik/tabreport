<h1 align="center">
  <a href="https://vthanik.github.io/tabreport/">
    <img src="https://vthanik.github.io/tabreport/favicon.svg" alt="" width="96">
  </a>
  <br>
  tabreport
</h1>

<p align="center">
  <b>Documentation</b>:
  <a href="https://vthanik.github.io/tabreport/guide/start.html">Get started</a>
  -
  <a href="https://vthanik.github.io/tabreport/guide/parts.html">User guide</a>
  -
  <a href="https://vthanik.github.io/tabreport/examples/">Examples</a>
  -
  <a href="https://vthanik.github.io/tabreport/reference/">API reference</a>
  |
  <a href="https://vthanik.github.io/tabreport/changelog.html">Changelog</a>
</p>

## tabreport: tables and figures on real pages

tabreport turns a data frame into pages for a clinical study report or a journal article. You write one
chain of steps and save it as PDF, Word, RTF and Excel. Key features are:

- **Real pages**: titles, column headers and notes on every page, and groups of rows that stay together
- **Many formats**: `.pdf`, `.docx`, `.rtf`, `.xlsx`, `.html`, `.md` and `.png` from the same report
- **Nothing else to install**: no Word, LaTeX or browser is needed to make the files
- **Measured columns**: columns are as wide as their text, and decimals line up
- **Figures**: plots from matplotlib, seaborn and plotnine, and PNG or JPEG files, get the same titles and notes
- **Notebooks**: Jupyter, Quarto and marimo show the table below the code
- **Any data frame**: pandas, Polars and PyArrow, or a [finished `great_tables` table](https://vthanik.github.io/tabreport/guide/great-tables.html)

tabreport does not calculate or sort: the counts and means must be in your data.
[`tabsummary`](https://github.com/vthanik/tabsummary) calculates them, and uses tabreport for its files. The
other limits are on [one page](https://vthanik.github.io/tabreport/guide/limits.html).

Say the name as "tabular report". You type it as `tabreport`.

## tabreport in action

### One chain makes a table

Each row of the data frame is one row of the table, and each step adds one part:

```python
import tabreport as tr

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
report.save("demographics.pdf", "demographics.docx", "demographics.rtf", "demographics.xlsx")
```

<img src="https://vthanik.github.io/tabreport/readme/demographics.png" width="760" alt="A page with the title Table 14.1.1, Demographics, Safety Population. Below it are the columns Placebo, Drug 50 and Drug 100 with N=86, N=96 and N=72, and the groups age, sex and race with indented rows.">

### Long tables

Every page has the header again, and `keep_together` ends a page only between two groups:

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

<img src="https://vthanik.github.io/tabreport/readme/adverse-events.png" width="880" alt="The first two pages of an adverse event table, side by side. Both have the title, the column headers and the note. The second says continued, and page 2 at the top right.">

### Figures

`tr.figure()` puts a plot on the page, with the same titles, notes and page lines as a table:

```python
import matplotlib.pyplot as plt

plot, axes = plt.subplots(figsize=(8, 3.6))
axes.plot(["Baseline", "Week 8", "Week 16"], [75.7, 73.4, 72.4], marker="o")
axes.set_ylabel("Mean blood pressure (mmHg)")

report = tr.figure(plot).title("Figure 14.2.1", "Mean Diastolic Blood Pressure")
```

<img src="https://vthanik.github.io/tabreport/readme/figure.png" width="620" alt="A line plot of the mean blood pressure at three visits, with the title Figure 14.2.1 above it.">

`tr.one_page([figure, table])` prints both on the same page. `tr.save([first, second], "all.pdf")` puts
several tables and figures in one file, with one count of the pages.

## Installation

tabreport is not on PyPI yet. Install it from GitHub, together with pandas or Polars:

```sh
pip install git+https://github.com/vthanik/tabreport pandas
```

It needs Python 3.11 or later. [Installation](https://vthanik.github.io/tabreport/guide/install.html) explains each step,
also for Windows, uv and Jupyter, and how to update. This is a first version, and names can still change until version 1.0.

<details>
<summary><b>With support for great_tables</b></summary>

```sh
pip install "tabreport[great-tables] @ git+https://github.com/vthanik/tabreport" pandas
```

</details>

## Use it with an AI assistant

The package has a skill: text files that tell Claude Code, Codex, Cursor and other assistants how to use it.

```text
/plugin install tabreport --marketplace vthanik/tabreport
```

That line is for Claude Code. For the others, type `npx skills add vthanik/tabreport` in a terminal. Then ask in
plain words. [Prompts to copy](https://vthanik.github.io/tabreport/skill.html) are on the website.

## Contributing

If a table comes out wrong, [open an issue](https://github.com/vthanik/tabreport/issues) with the smallest
data frame that shows it.

<details>
<summary><b>Run the tests and build the website</b></summary>

```sh
git clone https://github.com/vthanik/tabreport
cd tabreport
uv sync --all-groups --all-extras
uv run pytest -n 4
uv run python tools/build_site.py
```

The website is then in `site/_site/index.html`. The build runs every example, the ones in this file too, and
stops at the first error.

</details>

## License

tabreport is licensed under the [MIT License](LICENSE).
