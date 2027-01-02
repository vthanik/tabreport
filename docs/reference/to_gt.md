{{signature}}

## See also

- [`Report`](report.md) takes a table of `great_tables`.
- [Tables from `great_tables`](../guide/great-tables.md) in the guide.

## Examples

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

table = report.to_gt().opt_stylize(style=1)
print(type(table).__name__)
```
