# `tr.save()`

This puts several tables into one file. To save one table, end its chain with
[`.save()`](save.md).

{{signature}}

## Examples

```python
import tabular_report as tr

demo = tr.Report(tr.data.demographics()).title("Table 1", "Demographics")
vitals = tr.Report(tr.data.vital_signs()).title("Table 2", "Vital signs")

tr.save([demo, vitals], "all.docx", "all.pdf")
```

A single table has [`.save()`](save.md), which stands at the end of the chain.
