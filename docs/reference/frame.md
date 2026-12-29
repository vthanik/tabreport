{{signature}}

## See also

- [`Report.save`](save.md) writes the same values to a file with `data=True`.
- [Check the table](../guide/files.md#the-printed-values-to-check-the-table) in the guide.

## Examples

`frame` is a property, so write it without parentheses:

```python
import tabular_report as tr

report = tr.Report(
    tr.data.demographics(), columns={"stat_label": "Statistic", "placebo": "Placebo"}
)
print(report.frame.head(4))
```

Compare the printed values with those of another program:

```python
expected = ["86", "75.2 (8.59)", "76.0"]
print(report.frame["Placebo"].head(3).to_list() == expected)
```
