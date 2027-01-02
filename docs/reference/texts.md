{{signature}}

## See also

- [`Report.cells`](cells.md) changes the text of cells that you choose by a condition.
- [`Report.column_headers`](column_headers.md) names the columns.
- [`Report.precision`](precision.md) sets the decimals.
- [`Report.no_data`](no_data.md) sets the words of a table without rows.

## Examples

### Print other words

```python
import tabreport as tr

demo = tr.data.demographics()
report = (
    tr.Report(demo, row_labels="stat_label", row_groups="variable")
    .title("Demographics")
    .column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})
)

report.replace_text({"Age (years)": "Age at first dose (years)", "Mean (SD)": "Mean ± SD"})
```

### Where a table goes on

If a section goes on on the next page, its name is printed again with `(continued)`, as in
[Page layout](../guide/pages.md#a-table-that-is-too-long). This prints `(cont.)` instead:

```{.python .same}
report.texts({"(continued)": "(cont.)"})
```

An empty text prints nothing in this place: `.texts({"(continued)": ""})` leaves only the name. In a label of several
lines, the line goes and leaves no gap. So `.texts({"n (%)": ""})` takes "n (%)" out of all labels of the columns.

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

tr.Report(doses).precision(",.2f", columns="mean").formats(decimal_mark=",")
```

Only numbers change, so `Cream 10.5%` stays. In Excel a number stays a number, and Excel prints it with the mark of the
reader's computer.

A table of `tabsummary` takes the same step, before or after `tr.Report(table)`. There an interval gets a semicolon:
`45,1; 80,2`. For all tables of a study, write the step into [your own theme](own_theme.md):
`tr.Theme().texts(decimal_mark=",")`. A figure has to say it itself, `figure.texts(decimal_mark=",")`.

### Dates in another format

Dates print as `2027-01-02`. `dates=` prints them as your study does:

```python
listing = pd.DataFrame(
    {
        "subject": ["101", "102"],
        "start": pd.to_datetime(["2027-01-02", "2027-01-15"]),
        "dose": pd.to_datetime(["2027-01-02 09:05", "2027-01-15 14:30"]),
    }
)

tr.Report(listing).formats(dates="%d%b%Y").formats(dates="%d%b%Y %H:%M")
```

| You write | It prints |
|---|---|
| `"%d%b%Y"` | 02Jan2027 |
| `"%d %B %Y"` | 02 January 2027 |
| `"%-d.%-m.%Y"` | 2.1.2027, the minus takes the zero away |
| `"%d%b%Y %H:%M"` | 02Jan2027 09:05 |
| `lambda day: day.strftime("%d%b%Y").upper()` | 02JAN2027 |

- A format without a time changes the columns of dates. A format with a time changes the columns with a time of day. So
  a time never gets lost, and a table with both takes two calls, as above. With one call, a warning names the columns
  that stay as they are and shows the second call.
- The names of months and days are English on every computer.
- For one column alone, use [`.precision()`](precision.md) with a function.
- In a theme, the formats are for all tables of the study. Write both, because some listings have times:
  `tr.Theme().texts(dates="%d%b%Y").texts(dates="%d%b%Y %H:%M")`. A table without dates stays as it is.

Dates that are text in the data stay as they are. Make dates of them first:

```{.python .error}
text = pd.DataFrame({"subject": ["101"], "start": ["2027-01-02"]})
tr.Report(text).texts(dates="%d%b%Y")._repr_html_()
```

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
