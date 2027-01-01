{{signature}}

## See also

- [`Report.section_headings`](section_headings.md) says where the names of the sections stand.
- [Empty lines](../guide/groups.md#empty-lines) in the guide.

## Examples

### After each value of a column

```python
import tabreport as tr

vitals = tr.data.vital_signs().query("visit in ['Baseline', 'Week 8']")
vitals = vitals[vitals["stat_label"].isin(["n", "Mean (SD)"])].head(8)
report = (
    tr.Report(vitals, row_labels="stat_label", sections=["param", "visit"])
    .section_headings("column")
    .column_headings({"placebo": "Placebo", "drug_50": "Drug 50"})
)

report.blank_lines(after="param")
```

### Print no empty lines

```python
report.blank_lines(visible=False)
```
