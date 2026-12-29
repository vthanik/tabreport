# `.big_n()`

{{signature}}

## See also

- [`.spanners()`](spanners.md) for a heading over several columns.
- [Headings](../guide/headings.md) in the guide.

## Examples

```python
import tabular_report as tr

demo = tr.data.demographics()
arms = {"placebo": "Placebo", "drug_50": "Drug 50"}

tr.Report(demo, columns={"stat_label": "Statistic", **arms}).big_n(
    {"placebo": 86, "drug_50": 96}
)
```

`text=` changes how the number is printed. `{n}` [stands for it](../guide/placeholders.md):

```python
tr.Report(demo, columns={"stat_label": "Statistic", **arms}).big_n(
    {"placebo": 86, "drug_50": 96}, text="(N = {n})"
)
```
