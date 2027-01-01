{{signature}}

## See also

- [`Report.cells`](cells.md) changes the text of cells that you choose by a condition.
- [`Report.column_headings`](column_headings.md) names the columns.
- [`Report.precision`](precision.md) sets the decimals.
- [`Report.no_data`](no_data.md) sets the words of a table without rows.

## Examples

### Print other words

```python
import tabreport as tr

demo = tr.data.demographics()
report = (
    tr.Report(demo, row_labels="stat_label", sections="variable")
    .title("Demographics")
    .column_headings({"placebo": "Placebo", "drug_50": "Drug 50"})
)

report.texts({"Age (years)": "Age at first dose (years)", "Mean (SD)": "Mean ± SD"})
```

### Where a table goes on

If a section goes on on the next page, its name is printed again with `(continued)`, as in
[Page layout](../guide/pages.md#a-table-that-is-too-long). This prints `(cont.)` instead:

```{.python .same}
report.texts({"(continued)": "(cont.)"})
```

An empty text prints nothing in this place: `.texts({"(continued)": ""})` leaves only the name. In a heading of several
lines, the line goes and leaves no gap. So `.texts({"n (%)": ""})` takes "n (%)" out of all headings of the columns.

### A decimal comma

`decimal_mark=","` prints 1,5 instead of 1.5. The thousands then have a point.

```python
import pandas as pd

doses = pd.DataFrame(
    {
        "drug": ["Cream 10.5%", "Tablet"],
        "subjects": [86, 1240],
        "mean": [1.25, 1234.5],
    }
)

tr.Report(doses).precision(",.2f", columns="mean").texts(decimal_mark=",")
```

Only numbers change, so `Cream 10.5%` stays. In Excel a number stays a number, and Excel prints it with the mark of the
reader's computer.

A table of `tabsummary` takes the same step, before or after `tr.Report(table)`. There an interval gets a semicolon:
`45,1; 80,2`. For all tables of a study, write the step into [your own theme](own_theme.md):
`tr.Theme().texts(decimal_mark=",")`. A figure has to say it itself, `figure.texts(decimal_mark=",")`.

### When the cells are finished text

The report cannot know which of these texts are numbers, so it changes none:

```{.python .error}
finished = pd.DataFrame({"row": ["Mean (SD)"], "drug": ["63.3 (9.1)"]})
tr.Report(finished).texts(decimal_mark=",")._repr_html_()
```

### When nothing has this text

```{.python .error}
report.texts({"Mean(SD)": "Mean"})._repr_html_()
```
