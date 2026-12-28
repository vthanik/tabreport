# `.title()`

{{signature}}

## Examples

Each text is one line. Curly brackets have a meaning in titles, so write `{{` to print one.

```python
import tabular_report as tr

demo = tr.data.demographics()

tr.Report(demo, columns=["stat_label", "placebo"]).title(
    "Table 14.1.1", "Demographics", "Safety Population"
)
```
