{{signature}}

## See also

- [`Report`](report.md) names the column with `row_labels=`, and its indent with `indent=`.
- [`Report.column_headings`](column_headings.md) sets the other headings.

## Examples

```python
import tabreport as tr

demo = tr.data.demographics().head(5)
report = tr.Report(demo, row_labels="stat_label").column_headings(
    {"placebo": "Placebo", "drug_50": "Drug 50"}
)

report.row_labels("Age (years)", italic=True, width=2)
```
