{{signature}}

## See also

- [`Report`](report.md) names the column with `row_labels=`, and its indent with `indent=`.
- [`Report.column_labels`](column_labels.md) sets the text above them, and the other column labels.

## Examples

### Set the width

`width=` is in inches, or text such as `"50mm"` or `"40%"`:

```python
import tabreport as tr

demo = tr.data.demographics().head(5)
report = tr.Report(demo, row_labels="stat_label").column_labels(
    {"placebo": "Placebo", "drug_50": "Drug 50"}
)

report.column_labels(row_labels="Age (years)").row_labels(width=2)
```

### Change the look

The look is for the row labels. The text above them keeps its own, which [`.column_labels()`](column_labels.md) sets:

```python
report.row_labels(italic=True, color="navy", background="#e8eef6")
```

```python
report.row_labels(bold=True, underline=True, fontsize=9)
```

`align=` moves the row labels and the text above them:

```python
report.column_labels(row_labels="Age (years)").row_labels(align="right")
```

### Keep long labels on one line

A long label breaks into two lines if the column is too narrow. `wrap=False` makes the column as wide as the longest
label. Here the second table has it:

```python
races = tr.data.demographics().tail(4)
names = {"placebo": "Placebo", "drug_50": "Drug 50"}
narrow = tr.Report(races, row_labels="stat_label").column_labels(names).page(width="3.5in")

narrow
```

```python
narrow.row_labels(wrap=False)
```
