{{signature}}

## See also

- [`Report.cells`](cells.md) changes the text of cells that you choose by a condition.
- [`Report.column_headings`](column_headings.md) names the columns.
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

This prints `(cont.)` instead of `(continued)`:

```{.python .same}
report.texts({"(continued)": "(cont.)"})
```

### When nothing has this text

```{.python .error}
report.texts({"Mean(SD)": "Mean"})._repr_html_()
```
