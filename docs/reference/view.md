{{signature}}

## See also

- [`Report.page`](page.md) sets the pages of a file.
- [Notebooks](../guide/notebooks.md) in the guide explains Jupyter, marimo and Quarto.

## Examples

### Display a few rows at a time

```python
import tabular_report as tr

events = tr.data.adverse_events()
report = tr.Report(events, columns=["term", "placebo", "drug_50", "drug_100"])

report.view(rows=5)
```

The same setting limits the output in a [terminal](../guide/notebooks.md#in-a-terminal):

```python
print(report.view(rows=5))
```

### Display the whole table

```{.python .skip}
report.view(rows="all")
```

### When the number is not valid

```{.python .error}
report.view(rows=0)
```
