# `tr.save()`

This puts several tables and figures into one file. To save one table, end its chain with
[`.save()`](save.md).

{{signature}}

## See also

- [`.save()`](save.md) for one table.

## Examples

```python
import tabular_report as tr

demo = tr.Report(tr.data.demographics()).title("Table 1", "Demographics")
vitals = tr.Report(tr.data.vital_signs()).title("Table 2", "Vital signs")

tr.save([demo, vitals], "all.docx", "all.pdf")
```

One CSV file with the printed values of each table, `all-1.csv` and `all-2.csv`:

```python
tr.save([demo, vitals], "all.rtf", data=True)
```

A [figure](figure.md) can stand in the same list.

A single table has [`.save()`](save.md), which stands at the end of the chain.
