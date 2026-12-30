{{signature}}

## See also

- [`Report.split_by`](split_by.md) starts a new page for each value of a column.
- [`Report.page`](page.md) keeps groups on one page with `keep_together`.
- [All ways to show groups](../guide/groups.md) and [Add a blank line](../guide/groups.md#add-a-blank-line)
  in the guide.

## Examples

### Print a heading above each group

```python
import tabreport as tr

demo = tr.data.demographics()
columns = {"stat_label": "Statistic", "placebo": "Placebo", "drug_50": "Drug 50"}

tr.Report(demo, columns=columns).groups("variable")
```

### Nest two groups

The first column is the outer group:

```python
vitals = tr.data.vital_signs()
vitals = vitals[vitals["stat_label"].isin(["n", "Mean (SD)"])].head(6)

tr.Report(vitals, columns=columns).groups("param", "visit")
```

### Print the group in its own column

`display="column"` prints each name once, as in a listing:

```python
listing = tr.Report(demo, columns={"variable": "Parameter", **columns})

listing.groups("variable", display="column")
```

`display="repeat"` prints it on every row:

```python
listing.groups("variable", display="repeat")
```

### Control the empty lines

Add an empty line between the groups of a listing:

```python
listing.groups("variable", display="column", blank_line=True)
```

With two grouping columns, name the one that adds the line. Here it is `param`, the vital sign, so a
new visit adds no line:

```python
vitals = tr.data.vital_signs()
vitals = vitals[vitals["stat_label"].isin(["n", "Mean (SD)"])].head(12)

tr.Report(vitals, columns=columns).groups("param", "visit", blank_line="param")
```

If the table prints its groups in its own rows, group by a column that is not printed. Here it is
`soc`, which holds the class of each row. It is not listed in `columns`, so it only sets the empty
lines:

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

### When a column does not exist

```{.python .error}
tr.Report(demo, columns=columns).groups("Variable")
```
