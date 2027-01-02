# Words in curly brackets

Some texts have a word in curly brackets, such as `Page {page} of {pages}`. You type the
word, and the package prints the value. Each word works only in its own place.

## All the words

| You type | It prints | Example | Used in |
|---|---|---|---|
| `{page}` | The number of this page | `2` | `.page_header()`, `.page_footer()` |
| `{pages}` | The number of pages in the whole file | `5` | `.page_header()`, `.page_footer()` |
| `{table_page}` | The number of this page in its table | `1` | `.page_header()`, `.page_footer()` |
| `{table_pages}` | The number of pages of this table | `3` | `.page_header()`, `.page_footer()` |
| `{program}` | The name of the Python file that makes the table | `t_14_1_1.py` | `.page_header()`, `.page_footer()`, `.add_footnote()` |
| `{program_path}` | The same, with its folders | `/study/t_14_1_1.py` | `.page_header()`, `.page_footer()`, `.add_footnote()` |
| `{datetime}` | The date and time when the table is made, in UTC (world time) | `28DEC2026 17:55:14` | `.page_header()`, `.page_footer()`, `.add_footnote()` |
| `{n}` | The number of subjects in the column | `86` | `n_text=`, and the labels of `.column_headers()` |
| `{name}` | The name of the table in `tr.Report({"t_14_1_1": table})` | `t_14_1_1` | file names in `.save()` |
| The name of a page column, for example `{sex}` | The value of this page | `F` | `.title()`, `.add_footnote()`, file names in `.save()` |

!!! note "In a notebook"

    In a notebook there is no Python file, so `{program}` and `{program_path}` print
    `<interactive>`.

## Page numbers, program and date

```{.python .pages}
import tabreport as tr

demo = tr.data.demographics()
report = tr.Report(
    demo, row_labels="stat_label", row_groups="variable", columns=["placebo", "drug_50"]
).column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})

report.page_header(left="Study ABC-123", right="Page {page} of {pages}").page_footer(
    left="Made on {datetime} UTC"
)
```

In a file with many tables, `{table_page}` and `{table_pages}` count the pages of each table by itself:

```{.python .pages}
both = tr.Report([report, report.title("The same table again")])

both.page_header(
    left="Page {page} of {pages}", right="Page {table_page} of {table_pages} of this table"
)
```

In a Word or RTF file, Word counts the pages itself. If you add text to the file, the numbers
are still right. A Markdown file has no pages, so it prints `Page 1 of 1`. The web view
shows no page header and no page footer.

Word calculates `{table_page}` and `{table_pages}` too, but not always when it opens the file. If every page says 1, or
the numbers look wrong after a change, open the print preview, and Word counts again.

In an Excel file, each sheet is one table. With `{table_page}`, the pages of each sheet begin at 1. If you also write
`{page}`, both print the same number. `{pages}` and `{table_pages}` are both the number of pages that Excel prints at one
time, so print one sheet at a time if you need the total of one table.

## The number of subjects

`{n}` stands for the number in `n_text=`. If you say nothing, the text is `N={n}`, on a line of its own.
Beside a name, such as "Women (N=53)", the text gets brackets.

```python
report.column_headers(n={"Placebo": 86, "Drug 50": 96}, n_text="N={n}")
```

In the label itself, `{n}` prints the number behind the name, on the same line:

```python
report.column_headers(
    {"placebo": "Placebo (N={n})", "drug_50": "Drug 50 (N={n})"},
    n={"Placebo": 86, "Drug 50": 96},
)
```

!!! tip "N or n"

    `N` and `n` are not the same in a clinical table. `N`, in the column header, is the number of
    subjects in the group. `n`, in a row, is how many of them that row counts. In the table
    above, the row name `n` comes from the data.

## The value of a page

With [`pages=`](groups.md#one-page-for-each-value), the name of the column stands for the value of the page:

```python
bp = tr.data.blood_pressure_by_sex().query("visit == 'Baseline' and paramcd == 'DIABP'")

(
    tr.Report(bp, row_labels="stat_label", pages="sex", columns=["placebo", "drug_50"])
    .title("Diastolic blood pressure, {sex}")
    .column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})
    .replace_text({"F": "women", "M": "men"})
)
```

## To print a curly bracket

Write it twice. `{{` prints `{`, and `}}` prints `}`. This is for titles, footnotes and
the page header and footer. Values in your data are printed as they are.

A word that is not known in that place gives an error, so a typing mistake never reaches your
table:

```{.python .error}
report.page_header(right="Page {page} of {npages}")
```
