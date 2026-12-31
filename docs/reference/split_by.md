{{signature}}

## See also

- [`Report.section`](section.md) prints the same line for a table that you made for one value.
- [`Report.groups`](groups.md) keeps the groups on the same page.
- [`Report.page`](page.md) sets the paper and other page breaks.
- [One page for each value](../guide/groups.md#one-page-for-each-value) in the guide.

## Examples

### Print one section for each value

```python
import tabreport as tr

bp = tr.data.blood_pressure_by_sex()
report = (
    tr.Report(bp, columns=["stat_label", "placebo", "drug_50", "drug_100"])
    .title("Blood Pressure by Sex")
    .groups("param", "visit")
)

report.split_by("sex")
```

### Change the text around a section

`label` and `note` can name any column that has one value in each section. Here `sex_n` is a column
with the number of subjects of that sex:

```python
report.split_by("sex", label="Sex: {sex}", note="{sex_n} subjects.")
```

### Give each section its own numbers of subjects

```python
report.split_by(
    "sex",
    label="Sex: {sex}",
    show_n={
        "F": {"placebo": 53, "drug_50": 55, "drug_100": 35},
        "M": {"placebo": 33, "drug_50": 41, "drug_100": 37},
    },
)
```

### When a placeholder is not a column

```{.python .error}
report.split_by("sex", label="Sex: {gender}")
```
