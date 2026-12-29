{{signature}}

## See also

- [`Report.save`](save.md) saves a single report, at the end of its chain.
- [`figure`](figure.md) creates a report from a plot.
- [Files](../guide/files.md) in the guide.

## Examples

### Save two tables to one file

```python
import tabular_report as tr

demo = tr.Report(tr.data.demographics()).title("Table 1", "Demographics")
vitals = tr.Report(tr.data.vital_signs()).title("Table 2", "Vital Signs")

tr.save([demo, vitals], "all.docx", "all.pdf")
```

### Save the printed values of each table

This also writes `all-1.csv` and `all-2.csv`:

```python
tr.save([demo, vitals], "all.rtf", data=True)
```

### When a report is not in a list

```{.python .error}
tr.save(demo, "all.pdf")
```
