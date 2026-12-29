# `.frame`

{{signature}}

## See also

- [`.save(data=True)`](save.md) writes the same values to a CSV file beside the table.
- [Check the table](../guide/files.md#the-printed-values-to-check-the-table) in the guide.

## Examples

```python
import tabular_report as tr

report = tr.Report(
    tr.data.demographics(), columns={"stat_label": "Statistic", "placebo": "Placebo"}
)
print(report.frame.head(4))
```
