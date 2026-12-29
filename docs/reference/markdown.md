# `tabular_report.markdown`

```{.python .skip}
tr.markdown(text)
```

| Mark | Prints |
|---|---|
| `**text**` | bold |
| `*text*` | italic |
| `x^2^` | raised text |
| `H~2~O` | lowered text |
| `[text](https://example.com)` | a link |

Use it for titles, notes and labels. For a whole column, write
`.style(columns="comment", format=tr.markdown)`.

## See also

- [`Report.title`](title.md) and [`Report.footnote`](footnote.md) take such a text.
- [`.style(format=tr.markdown)`](style.md) for the cells of a column.

## Examples

Text from your data is printed as it is, so `p*` stays `p*`. Use `tr.markdown()` where you
want bold, italic, raised or lowered text:

```python
import pandas as pd
import tabular_report as tr

pk = pd.DataFrame({"name": ["C~max~", "AUC~0-24~"], "value": ["12.4", "101.7"]})

(
    tr.Report(pk, columns={"name": "Parameter", "value": "Value"})
    .title(tr.markdown("*Pharmacokinetics* at 5 mg/m^2^"))
    .style(columns="name", format=tr.markdown)
)
```
