{{signature}}

## See also

- [`Report.title`](title.md) sets the text above the table.
- [Titles and footnotes](../guide/notes.md) in the guide.

## Examples

### Add a plain line

```python
import tabreport as tr

demo = tr.data.demographics()
report = (
    tr.Report(
        demo,
        row_labels="stat_label",
        row_groups="variable",
        columns=["placebo", "drug_50"],
    )
    .title("Demographics")
    .column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})
)

report.add_footnote("Source: the public CDISC pilot study.")
```

### Mark a column, a row or a cell

The marks are given in the order in which people read the table:

```python
(
    report.add_footnote("Both sexes together.", columns="Placebo")
    .add_footnote("At the first visit.", rows="Age (years)")
    .add_footnote("Standard deviation.", rows="Mean (SD)")
    .add_footnote("One value is estimated.", rows="Median", columns="Drug 50")
)
```

### Explain abbreviations

They stand in one line below the other footnotes, from A to Z:

```python
report.add_footnote(
    {"SD": "standard deviation", "Q1, Q3": "first and third quartile"}
)
```

### Mark rows by a condition

`rows=` also takes a column of the data and its value. The column does not have to be printed. Every row with this value
gets the mark:

```python
report.add_footnote(
    "Missing values are not counted.", rows={"stat_label": ["Mean (SD)", "Median"]}
)
```

### Print the name of the program and the time

`{program}` is the name of the Python file that makes the table, `{program_path}` its name with the folders, and `{datetime}`
the time in UTC:

```python
report.add_footnote("Program: {program}, {datetime} UTC")
```

To print it below every table, write this step once in [your own theme](own_theme.md#a-footnote-for-every-table).

### Change the look of all footnotes

The look is always for all footnotes, also if the call adds one. `bold=` and `underline=` take `True` or `False`, as
`italic=` does:

```python
noted = report.add_footnote("SD = standard deviation.").add_footnote(
    "Source: the public CDISC pilot study."
)

noted.add_footnote(italic=True, fontsize=8, color="dimgray")
```

```python
noted.add_footnote(bold=True, underline=True, align="center", background="#f2f2f2")
```

### Print no footnotes

`visible=False` hides all of them, and their marks in the table:

```python
noted.add_footnote(visible=False)
```

### When the place does not exist

```{.python .error}
report.add_footnote("All groups together.", columns="placebos")._repr_html_()
```
