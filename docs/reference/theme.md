{{signature}}

## See also

- [`Theme`](own_theme.md) makes a theme of your own.
- [One look for all tables](../guide/house-style.md) in the guide.

## Examples

### The look of a journal article

Without this step a report has the theme `"clinical"`. `"journal"` has another font, upright paper and no empty lines:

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
    .title("Table 1", "Demographics")
    .column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})
)

report.theme("journal")
```

### The layout of the FDA safety guide

`"fda"` has a line between two blocks of rows, and the title is one bold line at the left. [One look for all
tables](../guide/house-style.md#the-layout-of-the-fda-safety-guide) says more:

```python
report.row_labels(header="Characteristic").theme("fda")
```

### A step wins over the theme

It does not matter which of the two you write first:

```python
report.row_groups(bold=False).theme("journal")
```

### Your own theme

```python
ours = tr.Theme("journal").column_headers(color="navy")

report.theme(ours)
```

### When there is no such theme

```{.python .error}
report.theme("jurnal")
```
