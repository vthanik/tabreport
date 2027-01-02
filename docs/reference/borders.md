{{signature}}

## See also

- [`Report.cells`](cells.md) sets colours and the background.
- [Lines](../guide/styling.md#lines) in the guide lists all places.

## Examples

### Change the lines of the table

```python
import tabreport as tr

demo = tr.data.demographics().head(5)
report = tr.Report(
    demo, row_labels="stat_label", columns=["placebo", "drug_50"]
).column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})

report.borders("above column headers", "below table", linewidth=1.5).borders(
    "below column headers", linestyle="double"
)
```

### Draw a line at some rows or columns

```python
report.borders("above", rows="Median", linestyle="dashed").borders(
    "left", columns="Drug 50", color="navy"
)
```

### Around every cell, and none

```python
report.borders("all")
```

```python
report.borders(visible=False)
```

With a place, `visible=False` removes only this line:

```python
report.borders("below table", visible=False)
```

### When there is no such place

```{.python .error}
report.borders("top")
```
