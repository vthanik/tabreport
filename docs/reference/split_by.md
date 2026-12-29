{{signature}}

## See also

- [`Report.groups`](groups.md) keeps the groups on the same page.
- [`Report.page`](page.md) for the paper and the page breaks.

## Examples

```python
import tabular_report as tr

bp = tr.data.blood_pressure_by_sex()

(
    tr.Report(bp, columns=["stat_label", "placebo", "drug_50", "drug_100"])
    .title("Blood pressure by sex")
    .groups("param", "visit")
    .split_by("sex", label="Sex: {sex}", note="{sex_n} subjects.")
)
```
