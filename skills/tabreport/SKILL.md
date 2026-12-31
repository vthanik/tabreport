---
name: tabreport
description: >
  Lay out finished tables and figures on real pages in Python with tabreport, and save them as PDF, Word
  (docx), RTF, Excel (xlsx), HTML or Markdown. Use it for tables, listings and figures of a clinical study report or a
  journal article: titles, notes with marks, page headers with page numbers, headings that repeat on the next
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
`python -c "import tabreport as tr; help(tr.Report.page)"`. The website has examples of each one:
<https://vthanik.github.io/tabreport/reference/page.html>, with the name of the method in the address.

## Install

It is not on PyPI, and `pip install tabreport` does not work. Install it from GitHub:

```bash
pip install git+https://github.com/vthanik/tabreport pandas
```

## Workflow

1. **Get the numbers first.** From `tabsummary` (`tr.Report(table)` takes its table as it is), or from a data
   frame with the final text in its cells.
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
        columns={
            "stat_label": "Statistic",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
        },
    )
    .title("Table 14.1.1", "Demographics", "Safety population")
    .show_n({"placebo": 86, "drug_50": 96, "drug_100": 72})
    .spanners({"Active drug": ["drug_50", "drug_100"]})
    .groups("variable")
    .footnote("SD = standard deviation.")
    .page(page_header={"right": "Page {page} of {npages}"})
)
report.save("demographics.pdf", "demographics.docx", "demographics.rtf", "demographics.xlsx")
```

- **`columns=` chooses, orders and labels** the columns: the name in the data first, then the label. A column that
  is not named is left out. `\n` starts a new line in a label.
- **Every step gives a new report.** `report.title("...")` alone changes nothing: write
  `report = report.title("...")`.
- The ending of the file name decides the format.

## Which method

| The user wants | Write |
|---|---|
| Titles, one text for each line | `.title("Table 1", "Subtitle")` |
| A note below the table | `.footnote("Text.")` |
| Long notes: the second line starts under the text | `.style(part="footnote", hanging=True)` |
| The table as a picture | `.save("table-1.png")`, needs the package `pypdfium2` |
| The table in Excel, one sheet for each report | `.save("table-1.xlsx")` or `tr.save([a, b], "all.xlsx")` |
| A note with a mark at a cell | `.footnote("Text.", rows={"stat_label": "Mean (SD)"}, columns="placebo")` |
| N below the column labels | `.show_n({"placebo": 86}, text="(N={n})")` |
| A heading over several columns | `.spanners({"Active": ["drug_50", "drug_100"]})` |
| Rows below a heading | `.groups("variable")` |
| An indent from a column with a number | `.style(columns="term", indent_by="indent_level")` |
| Bold, color, border, number format | `.style(rows={"row_type": "soc"}, bold=True)`, `.style(columns="price", format=",.2f")` |
| Paper, margins, font, page breaks, lines | `.page(...)`, see `references/pages.md` |
| One table for each value of a column | `.split_by("sex", label="Sex: {sex}")` |
| The same line on a table made for one value | `.section("Sex: Female")` |
| The look of a journal article | `.pipe(tr.journal)`, and `.page(footnote_place="table")` for the notes directly below the table |
| A plot with titles and notes | `tr.figure(plot).title(...)` |
| Two plots as one figure, with A and B | `tr.figure(ts.plot.combine([[a, b]], letters=True))`, from `tabsummary` |
| A figure and a table on one page | `tr.one_page([figure, table])` |
| Several outputs in one file | `tr.save([first, second], "all.pdf")`, with one count of the pages |
| A table in an existing Word file | `.to_docx(document, at="[Table 1]")` |

## Choose rows and columns

`rows=` in `.style()` and `.footnote()` takes a dictionary, `{"stat_label": "n"}` or `{"variable": ["age", "sex"]}`,
or a function of the data frame, `lambda df: df["units"] < 100`. A comparison that was calculated before,
`demo["stat_label"] == "n"`, is an error.

`columns=` takes a name of the data or a list of names, not the printed label.

## Common mistakes

| Mistake | Correct |
|---|---|
| Grouped pandas data with the names in the index | `data.reset_index()` first |
| `{` in a title or note | Write it twice: `{{` |
| A title with one text and `\n` for all lines | One text for each line: `.title("Table 1", "Subtitle")` |
| `rows=` matches no row (a warning) | Print the values of the column. `Mean(SD)` is not `Mean (SD)` |
| `(continued)` is missing in Word or RTF | Add `rows_per_page=`: without it, Word breaks the pages |
| The table is wider than the page (a warning) | See the end of `references/pages.md` |
| Styling a `great_tables` table with `.style()` | Style it in `great_tables`, before `tr.Report(gt_table)` |

An error names the parameter and what to write instead.

## References

| File | Read it for |
|---|---|
| `references/pages.md` | Paper, fonts, page breaks, repeated headings and columns, page headers |
| <https://vthanik.github.io/tabreport/examples/index.html> | Finished tables, listings and figures with their programs |
