{{signature}}

## See also

- [`Report.split_by`](split_by.md) starts a new page for each value.
- [All ways to show groups](../guide/groups.md) in the guide.
- [Add a blank line](../guide/groups.md#add-a-blank-line) in the guide, for each kind of table.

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

An empty line before each class, in a table that has the classes in its own rows. `soc` is not in
`columns=`, so it does not print:

```python
(
    tr.Report(
        tr.data.adverse_events().head(9),
        columns={"term": "Class and term", "placebo": "Placebo", "drug_50": "Drug 50"},
    )
    .groups("soc", display="column", blank_line=True)
    .style(columns="term", indent_by="indent_level")
)
```
