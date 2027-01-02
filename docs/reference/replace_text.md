{{signature}}

## See also

- [`Report.cells`](cells.md) changes the text of cells that you choose by a condition.
- [`Report.column_headers`](column_headers.md) names the columns.
- [`Report.formats`](formats.md) prints a decimal comma, or dates in another format.
- [`Report.no_data`](no_data.md) sets the words of a table without rows.

## Examples

### Print other words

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

report.replace_text(
    {"Age (years)": "Age at first dose (years)", "Mean (SD)": "Mean ± SD"}
)
```

### Where a table goes on

If a row group goes on on the next page, its name is printed again with `(continued)`, as in
[Page layout](../guide/pages.md#a-table-that-is-too-long). This prints `(cont.)` instead:

```{.python .same}
report.replace_text({"(continued)": "(cont.)"})
```

An empty text prints nothing in this place: `.replace_text({"(continued)": ""})` leaves only the name. In a label of several
lines, the line goes and leaves no gap. So `.replace_text({"n (%)": ""})` takes "n (%)" out of all column headers.

### When nothing has this text

```{.python .error}
report.replace_text({"Mean(SD)": "Mean"})._repr_html_()
```
