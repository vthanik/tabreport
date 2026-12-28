# `.split_by()`

{{signature}}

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
