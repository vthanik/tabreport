# Words in curly brackets

Some texts have a word in curly brackets, such as `Page {page} of {npages}`. You type the
word, and the package prints the value. Each word works only in its own place.

## All the words

| You type | It prints | Example | Used in |
|---|---|---|---|
| `{page}` | The number of this page | `2` | `.page()` |
| `{npages}` | The number of pages in the whole file | `5` | `.page()` |
| `{program}` | The name of the Python file that makes the table | `t_14_1_1.py` | `.page()` |
| `{program_path}` | The same, with its folders | `/study/t_14_1_1.py` | `.page()` |
| `{datetime}` | The date and time when the table is made, in UTC (world time) | `28DEC2026 17:55:14` | `.page()` |
| `{n}` | The number of subjects in the column | `86` | `.show_n()` |
| The name of a column of your data, for example `{sex}` | The value of that column | `F` | `.split_by()` |

!!! note "In a notebook"

    In a notebook there is no Python file, so `{program}` and `{program_path}` print
    `<interactive>`.

## Page numbers, program and date

They stand in `page_header=` and `page_footer=` of [`.page()`](../reference/page.md). Put
them in the text where you want the value:

```{.python .pages}
import tabreport as tr

demo = tr.data.demographics()
columns = {"stat_label": "Statistic", "placebo": "Placebo", "drug_50": "Drug 50"}
report = tr.Report(demo, columns=columns).groups("variable")

report.page(
    page_header={"left": "Study ABC-123", "right": "Page {page} of {npages}"},
    page_footer={"left": "Made on {datetime} UTC"},
)
```

In a Word or RTF file, Word counts the pages itself. If you add text to the file, the numbers
are still right. A Markdown file has no pages, so it prints `Page 1 of 1`. The web view
shows no page header and no page footer.

## The number of subjects

[`.show_n()`](../reference/show_n.md) takes a number for each column. In `text=`, `{n}` stands
for that number. If you say nothing, the text is `N={n}`.

```python
report.show_n({"placebo": 86, "drug_50": 96}, text="(N={n})")
```

!!! tip "N or n"

    `N` and `n` are not the same in a clinical table. `N`, in the column header, is the number of
    subjects in the group. `n`, in a row, is how many of them that row counts. In the table
    above, the row name `n` comes from the data. Only `{n}` in brackets is filled in.

## A value from your data

[`.split_by()`](../reference/split_by.md) makes one table for each value of a column. In
`label=`, write the name of that column in brackets:

```python
bp = tr.data.blood_pressure_by_sex().query("visit == 'Baseline' and paramcd == 'DIABP'")

tr.Report(bp, columns=columns).split_by("sex", label="Sex: {sex}")
```

You can use other columns too, if they have only one value in each of these tables.

## To print a curly bracket

Write it twice. `{{` prints `{`, and `}}` prints `}`. This is for titles, notes, labels and
the page header and footer. Values in your data are printed as they are.

A word that is not known in that place gives an error, so a typing mistake never reaches your
table:

```{.python .error}
report.page(page_header={"right": "Page {pages}"}).save("table.pdf")
```
