{{signature}}

## See also

- [`Report.add_footnote`](add_footnote.md) adds text below the table.
- [`markdown`](markdown.md) formats words as bold, italic or raised.
- [Titles and footnotes](../guide/notes.md) in the guide.

## Examples

### Set several lines

```python
import tabreport as tr

demo = tr.data.demographics().head(5)
report = tr.Report(demo, row_labels="stat_label").column_headings(
    {"placebo": "Placebo", "drug_50": "Drug 50"}
)

report = report.title("Table 14.1.1", "Demographics", "Safety Population")
report
```

### Change only the look

```python
report.title(align="left", fontsize=11)
```

### Print the value of the page

```python
pressure = tr.data.blood_pressure_by_sex().query("paramcd == 'SYSBP'").groupby("sex").head(4)

(
    tr.Report(pressure, row_labels="stat_label", pages="sex")
    .title("Systolic blood pressure, {sex}")
    .column_headings({"placebo": "Placebo", "drug_50": "Drug 50"})
    .texts({"F": "women", "M": "men"})
)
```

### Print a curly bracket

```python
report.title("Set {{A, B}}")
```
