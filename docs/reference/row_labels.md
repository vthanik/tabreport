{{signature}}

## See also

- [`Report`](report.md) names the column with `row_labels=`, and its indent with `indent=`.
- [`Report.column_headers`](column_headers.md) sets the other column headers.

## Examples

### Set the width

`width=` is in inches, or text such as `"50mm"` or `"40%"`:

```python
import tabreport as tr

demo = tr.data.demographics().head(5)
report = tr.Report(
    demo, row_labels="stat_label", columns=["placebo", "drug_50"]
).column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})

report.row_labels(header="Age (years)").row_labels(width=2)
```

### `header=`: the text above the row labels

It stands above a column too, so it looks like the other column headers:

```python
report.row_labels(header="Characteristic")
```

### Change the look

The look is for the row labels. The text above them keeps its own, which [`.column_headers()`](column_headers.md) sets:

```python
report.row_labels(italic=True, color="navy", background="#e8eef6")
```

```python
report.row_labels(bold=True, underline=True, fontsize=9)
```

Name one row label to change only this row:

```python
report.row_labels("Median", italic=True)
```

`align=` moves the row labels and the text above them:

```python
report.row_labels(header="Age (years)").row_labels(align="right")
```

### Keep long labels on one line

A long label breaks into two lines if the column is too narrow. `wrap=False` makes the column as wide as the longest
label. Here the second table has it:

```python
races = tr.data.demographics().tail(4)
names = {"placebo": "Placebo", "drug_50": "Drug 50"}
narrow = (
    tr.Report(races, row_labels="stat_label", columns=list(names))
    .column_headers(names)
    .page(width="3.5in")
)

narrow
```

```python
narrow.row_labels(wrap=False)
```
