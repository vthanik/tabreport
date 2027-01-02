{{signature}}

## See also

- [`Report.save`](save.md) writes the same values to a file with `data=True`.
- [Check the table](../guide/files.md#the-printed-values-to-check-the-table) in the guide.

## Examples

`frame` is a property, so write it without brackets:

```python
import tabreport as tr

demo = tr.data.demographics().head(5)
report = tr.Report(
    demo, row_labels="stat_label", columns=["placebo", "drug_50"]
).column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})

print(report.frame.head(4))
```

Compare the printed values with those of another program:

```python
expected = ["86", "75.2 (8.59)", "76.0"]
print(report.frame["Placebo"].head(3).to_list() == expected)
```
