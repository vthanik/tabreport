{{signature}}

## See also

- [`Report.show_n`](show_n.md) prints the number of subjects below a column label.
- [Headings](../guide/headings.md) in the guide.

## Examples

### Add one heading

```python
import tabular_report as tr

demo = tr.data.demographics()
report = tr.Report(
    demo.head(5), columns=["stat_label", "placebo", "drug_50", "drug_100"]
)

report.spanners({"Active drug": ["drug_50", "drug_100"]})
```

### Add several headings

```python
report.spanners({"Control": ["placebo"], "Active drug": ["drug_50", "drug_100"]})
```

### Nest headings in two levels

```python
report.spanners({"Treatment": ["placebo", {"Active drug": ["drug_50", "drug_100"]}]})
```

### When a column has two headings

```{.python .error}
report.spanners({"Low dose": ["drug_50"], "Active drug": ["drug_50", "drug_100"]})
```
