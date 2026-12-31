{{signature}}

## See also

- [`Report.title`](title.md), [`Report.add_footnote`](add_footnote.md) and [`Report.column_headings`](column_headings.md) take such text.

## Examples

### Format a title, a heading and a footnote

```python
import pandas as pd
import tabreport as tr

pk = pd.DataFrame({"name": ["C~max~", "AUC~0-24~"], "value": ["12.4", "101.7"]})
report = tr.Report(pk, row_labels="name").column_headings(
    {"value": tr.markdown("**Value** (mg/m^2^)")}
)

report.title(tr.markdown("*Pharmacokinetics* at 5 mg/m^2^")).add_footnote(
    tr.markdown("See [the study](https://example.com).")
)
```

Without `tr.markdown()`, the text is printed as it is, as the row labels above.

### Format a column

`tr.markdown` is a function, so it can be the format of a column:

```python
report.precision(tr.markdown, columns="name")
```
