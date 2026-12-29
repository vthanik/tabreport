# `.spanners()`

{{signature}}

## See also

- [`.big_n()`](big_n.md) for the number of subjects.
- [Headings](../guide/headings.md) in the guide.

## Examples

```python
import tabular_report as tr

demo = tr.data.demographics()
columns = ["stat_label", "placebo", "drug_50", "drug_100"]

tr.Report(demo, columns=columns).spanners({"Active drug": ["drug_50", "drug_100"]})
```

Two levels:

```python
tr.Report(demo, columns=columns).spanners(
    {"Treatment": ["placebo", {"Active drug": ["drug_50", "drug_100"]}]}
)
```
