{{signature}}

## See also

- [`Theme`](own_theme.md) makes a theme of your own.
- [One look for all tables](../guide/house-style.md) in the guide.

## Examples

### The look of a journal article

```python
import tabreport as tr

demo = tr.data.demographics()
report = (
    tr.Report(demo, row_labels="stat_label", sections="variable")
    .title("Table 1", "Demographics")
    .column_headings({"placebo": "Placebo", "drug_50": "Drug 50"})
)

report.theme("journal")
```

### A step wins over the theme

It does not matter which of the two you write first:

```python
report.section_headings(bold=False).theme("journal")
```

### When there is no such theme

```{.python .error}
report.theme("jurnal")
```
