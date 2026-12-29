# `.groups()`

{{signature}}

## See also

- [`.split_by()`](split_by.md) starts a new page for each value.
- [All ways to show groups](../guide/groups.md) in the guide.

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

The group in every row:

```python
tr.Report(demo, columns={"variable": "Parameter", **columns}).groups(
    "variable", display="repeat"
)
```

An empty line between the groups of a listing:

```python
tr.Report(demo, columns={"variable": "Parameter", **columns}).groups(
    "variable", display="column", blank_line=True
)
```
