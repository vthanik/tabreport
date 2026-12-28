# `.groups()`

{{signature}}

## Examples

A heading above each group:

```python
import tabular_report as tr

demo = tr.data.demographics()
columns = {"stat_label": "Statistic", "placebo": "Placebo", "drug_50": "Drug 50"}

tr.Report(demo, columns=columns).groups("variable")
```

The group in its own column, printed once:

```python
tr.Report(demo, columns={"variable": "Parameter", **columns}).groups(
    "variable", display="column"
)
```
