{{signature}}

## See also

- [`Report.page`](page.md) for the pages of a file.
- [Notebooks](../guide/notebooks.md) in the guide.

## Examples

A long table, 5 rows at a time:

```python
import tabular_report as tr

events = tr.data.adverse_events()
report = tr.Report(events, columns=["term", "placebo", "drug_50", "drug_100"])

report.view(rows=5)
```

A [terminal](../guide/notebooks.md#in-a-terminal) shows the first rows of a long table. `.view()`
sets how many:

```python
print(report.view(rows=5))
```

The whole table, also if it has more than 100 rows:

```{.python .skip}
report.view(rows="all")
```

The [guide](../guide/notebooks.md#a-long-table) says what you see in Jupyter, marimo and Quarto.
