{{signature}}

## See also

- [`Report.spanners`](spanners.md) adds headings above several columns.
- [`Report.split_by`](split_by.md) has its own `show_n` for each section.
- [Headings](../guide/headings.md) in the guide.

## Examples

### Add the numbers of subjects

```python
import tabular_report as tr

demo = tr.data.demographics()
arms = {"placebo": "Placebo", "drug_50": "Drug 50"}
report = tr.Report(demo.head(5), columns={"stat_label": "Statistic", **arms})

report.show_n({"placebo": 86, "drug_50": 96})
```

### Change the text

`{n}` is replaced by the number:

```python
report.show_n({"placebo": 86, "drug_50": 96}, text="(N = {n})")
```

A text without `{n}` is printed as it is. This is for a table that says what its cells hold:

```python
report.show_n({"placebo": 86, "drug_50": 96}, text="n (%)")
```

### When a column is not printed

```{.python .error}
report.show_n({"drug_100": 72})
```
