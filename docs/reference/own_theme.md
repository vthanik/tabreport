{{signature}}

{{theme}}

## See also

- [`Report.theme`](theme.md) gives a report its theme.
- [Your own theme](../guide/house-style.md#your-own-theme) in the guide.

## Examples

### Write it once for all tables

```python
import tabreport as tr

ours = (
    tr.Theme("journal")
    .font("Arial", fontsize=9)
    .column_headings(background="#e8eef6")
    .page(size="a4")
)

demo = tr.data.demographics().head(5)
report = tr.Report(demo, row_labels="stat_label").column_headings({"placebo": "Placebo"})

report.theme(ours)
```

### What belongs to one table

```{.python .error}
tr.Theme().title("Table 1")
```

### When the computer does not have the font

```{.python .error}
tr.Theme().font("Ariel")
```
