# `.pipe()`

{{signature}}

## See also

- [`tr.journal`](journal.md) is a look that you can put into `.pipe()`.
- [One look for all tables](../guide/house-style.md) in the guide.

## Examples

Write the look of your team once, and use it for every table. Put it first, so that a
later step can still change it.

```python
import tabular_report as tr


def house_style(report):
    return report.page(font="Arial", font_size=9, lines="frame").style(
        part="header", background="#e8eef6"
    )


(
    tr.Report(tr.data.demographics(), columns=["stat_label", "placebo", "drug_50"])
    .pipe(house_style)
    .title("Demographics")
)
```
