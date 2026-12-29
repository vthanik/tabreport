# `.title()`

{{signature}}

## See also

- [`.footnote()`](footnote.md) for the lines below the table.
- [Words in curly brackets](../guide/placeholders.md), such as the page number.
- [`tr.markdown()`](markdown.md) for bold and raised letters.

## Examples

Each text is one line. Curly brackets have a meaning in titles, so write `{{` to print one.

```python
import tabular_report as tr

demo = tr.data.demographics()

tr.Report(demo, columns=["stat_label", "placebo"]).title(
    "Table 14.1.1", "Demographics", "Safety Population"
)
```
