---
name: tabreport
description: >
  Lay out finished tables and figures on real pages in Python with tabreport, and save them as PDF, Word
  (docx), RTF, Excel (xlsx), HTML or Markdown. Use it for tables, listings and figures of a clinical study report or a
  journal article: titles, footnotes with marks, page headers with page numbers, column headers that repeat on the next
  page, wide tables over several pages, several outputs in one file. Input is a pandas, Polars or PyArrow
  data frame, a great_tables table, a tabsummary table or a plot. Also use it when existing code imports
  tabreport. It does not calculate: for counts, means and tests use the tabsummary skill first.
license: MIT
compatibility: Python 3.11 or later
---

# tabreport

`import tabreport as tr`. One row of the data frame is one row of the printed table. The package does not
calculate and does not sort. Files need no Word, LaTeX or browser.

The package is new. Do not guess a parameter from another library: look it up in this skill, or run
`python -c "import tabreport as tr; help(tr.Report.cells)"`. The website has examples of each one:
<https://vthanik.github.io/tabreport/reference/cells.html>, with the name of the method in the address.

## Install

It is not on PyPI, and `pip install tabreport` does not work. Install it from GitHub:

```bash
pip install git+https://github.com/vthanik/tabreport pandas
```

## Workflow

1. **Get the numbers first.** From `tabsummary`, whose tables have the same steps and a `.save()` of their own, or from
   a data frame with the final text in its cells.
2. **Sort the data frame** on the numbers, not on the printed text: as text, `9 (10.5)` comes after `10 (11.6)`.
3. **Build the report in one chain** and print it: `print(report)` shows the table as text.
4. **Save it, and look at a page of the PDF** if you can read pictures: page breaks and widths are only there.

## One chain

```python
import tabreport as tr

demo = tr.data.demographics()  # an example data frame of the package

report = (
    tr.Report(
        demo,
        row_labels="stat_label",
        row_groups="variable",
        columns=["placebo", "drug_50", "drug_100"],
    )
    .title("Table 14.1.1", "Demographics", "Safety population")
    .column_headers(
        {
            "placebo": "Placebo",
            "Active drug": {"drug_50": "Drug 50", "drug_100": "Drug 100"},
        },
        n={"Placebo": 86, "Drug 50": 96, "Drug 100": 72},
    )
    .add_footnote({"SD": "standard deviation"})
    .page_header(right="Page {page} of {pages}")
)
report.save("demographics.pdf", "demographics.docx", "demographics.rtf", "demographics.xlsx")
```

- **`tr.Report()` says what the columns are for**: `row_labels=` names the rows, `indent=` holds 0, 1, 2 for the indent,
  `row_groups=` prints a name above the rows that belong together, `pages=` starts a new page for each value.
- **`columns=` chooses and orders** the other columns. Without it, all of them print.
- **`.column_headers()` only sets the text** above a column: `{"placebo": "Placebo"}`. A dictionary inside is a
  header over several columns. `\n` starts a new line.
- **Every step gives a new report.** `report.title("...")` alone changes nothing: write
  `report = report.title("...")`.
- The ending of the file name decides the format.

## Which step

| The user wants | Write |
|---|---|
| Titles, one text for each line | `.title("Table 1", "Subtitle")` |
| A footnote | `.add_footnote("Text.")` |
| A footnote with a mark at a cell | `.add_footnote("Text.", rows="Mean (SD)", columns="Placebo")` |
| Abbreviations in one line | `.add_footnote({"SD": "standard deviation"})` |
| A dash in the empty cells of all tables | `tr.Theme().cells(when="missing", text="-")` |
| One list of abbreviations for the study | `tr.Theme().add_footnote({"SD": "standard deviation", "AE": "adverse event"})`: each table or matplotlib figure prints only those that stand in it; give a plotnine plot or a picture file its own list |
| The program and the time below every table | `tr.Theme().add_footnote("Program: {program}, {datetime} UTC")` |
| N below the column headers | `n={"Placebo": 86}` in `.column_headers()`, or `n=safety`, the subject data of `tabsummary` |
| N for each page | `n={("F", "Placebo"): 53}`, the value of the page first |
| Other words around N, or none | `n_text="N = {n}"`, `n=False`; with `columns=` for some columns, in `tr.Theme()` for all tables |
| The same for N inside the table, "Women (N=53)" | it follows the column headers; only there: `.row_groups(n_text="{n}")`, `.row_groups(n=False)` |
| N behind the name, on one line | `{"placebo": "Placebo (N={n})"}` in `.column_headers()` |
| A header above the row labels | `.row_labels(header="Statistic")` |
| Names of the row groups in a column of their own | `tr.Report(data, row_groups=..., layout="tabular")` |
| "n (%)" or "Mean (SD)" with another text, or hidden | `.stat_labels({"n (%)": "No. (%)"})`, `.stat_labels(visible=False)`; for tables of `tabsummary`. In a data frame they are your own text: `.replace_text({"Mean (SD)": "Mean"})` |
| Bold, colour or other text in some cells | `.cells(rows={"row_type": "soc"}, bold=True)`, `.cells(when="missing", text="NE")` |
| Colour by the number in the cell | `.cells(columns=["week_8"], when=">=160", color="firebrick")` |
| Decimals | `.precision(".2f", columns="mean")`, `.precision(".1f", rows={"PARAMCD": "K"})` |
| A decimal comma, 1,5 | `.formats(decimal_mark=",")`, for numbers and tables of `tabsummary`, not for finished text |
| Hide a row or a column | `.cells(rows="Other", visible=False)` |
| Widths of columns | `.cells(width={"AEDECOD": "20%", "AESEV": "8%"})`, inches or a share of the page |
| A line | `.borders("below column headers", linewidth=1)`, `.borders("above", rows="Total")` |
| No empty lines, or other ones | `.blank_lines(visible=False)`, `.blank_lines(after="PARAM")` |
| Dates as 02Jan2027 | `.formats(dates="%d%b%Y")`, with the time `.formats(dates="%d%b%Y %H:%M")`, also in a theme; only for real dates, so use `pd.to_datetime()` for text; if a table has days and points in time, write both calls |
| Another text in place of one that the package prints | `.replace_text({"(continued)": "(cont.)"})` |
| Words on a page without data, also in the middle of the page | `.no_data("No subject had an event.", valign="middle")`, `column_headers=False` leaves out the column headers |
| Paper, margins, size of the text, width | `.page(orientation="portrait", fontsize=8, width="100%")` |
| "Page 1 of 3" of this table, in a file with many tables | `.page_header(right="Page {table_page} of {table_pages}")`; `{page}` and `{pages}` count the whole file |
| Lines at the edge of the paper | `.page_header(left=, center=, right=)`, `.page_footer(...)` |
| Page breaks | `.page_breaks(keep_together=True)`, see `references/pages.md` |
| The look of a journal article | `.theme("journal")` |
| The layout of the FDA safety guide | `.theme("fda")`, and `.row_labels(header="Characteristic")` for the header at the left. The FDA has not checked it |
| The font, or one look for all tables | `.theme(tr.Theme().font("Arial", fontsize=9))` |
| A plot with titles and footnotes | `tr.Report(plot).title(...)`, with `width=` or `height=` if needed |
| A figure and a table on one page | `tr.one_page([figure, table])` |
| Several outputs in one file | `tr.Report([first, second]).save("all.pdf")`, with one count of the pages |
| A list of tables in Word | nothing to write: every title is marked. In Word: References > Insert Table of Figures > Options > Table entry fields, identifier `T`, and `F` for figures |
| All tables of a study, a file for each and one for all | `tr.Report({"t_14_1_1": demo, "t_14_3_1": ae}).save("out/{name}.pdf", "out/{name}.docx", "out/all.pdf")`; if one fails or a file is locked, no file is written and the message says why |
| One file for each value of a page column | `.save("ae_{SEX}.docx")` |
| A table for an article in LaTeX | `.save("table1.tex")`, then `\input{table1.tex}` in the article |
| The printed values for checking | `.save("t.docx", data=True)`, or `.frame` |

## Choose rows and columns

`rows=` takes the printed text of a row, `"Mean (SD)"`, or a dictionary with conditions on any column of the data, printed
or not: `{"SEX": "F"}`, `{"SEX": ["F", "U"]}`, `{"day": ">=2"}`, `{"race": None}` for missing. Not a function and not a
comparison that was calculated before.

`columns=` takes the name of a column or its printed header, or a list of them. `when=` looks at the number in each
cell itself.

## Common mistakes

| Mistake | Correct |
|---|---|
| Grouped pandas data with the names in the index | `data.reset_index()` first |
| `{` in a title or footnote | Write it twice: `{{` |
| A title with one text and `\n` for all lines | One text for each line: `.title("Table 1", "Subtitle")` |
| `when=">=20"` on cells such as `17 (17.7)` | Keep the number in a column of its own: `rows={"percent": ">=20"}` |
| `.page(font="Arial")` | The font belongs to the theme: `.theme(tr.Theme().font("Arial"))` |
| Styling a `great_tables` table with `.cells()` | Style it in `great_tables`, before `tr.Report(gt_table)` |

An error names the word that is wrong and shows what to write instead.

## References

| File | Read it for |
|---|---|
| `references/pages.md` | Paper, fonts, page breaks, wide tables, one table for each value |
| <https://vthanik.github.io/tabreport/examples/index.html> | Finished tables, listings and figures with their programs |
