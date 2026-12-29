{{signature}}

## See also

- [`Report.title`](title.md) and [`Report.footnote`](footnote.md) accept such text.
- [`Report.style`](style.md) applies it to a whole column with `format=tr.markdown`.

## Examples

### Format a title and a column

```python
import pandas as pd
import tabular_report as tr

pk = pd.DataFrame({"name": ["C~max~", "AUC~0-24~"], "value": ["12.4", "101.7"]})
report = tr.Report(pk, columns={"name": "Parameter", "value": "Value"})

report.title(tr.markdown("*Pharmacokinetics* at 5 mg/m^2^")).style(
    columns="name", format=tr.markdown
)
```

Without `tr.markdown()`, the text is printed as it is:

```python
report.title("*Pharmacokinetics* at 5 mg/m^2^")
```

### Format a label and a footnote

```python
tr.Report(
    pk, columns={"name": "Parameter", "value": tr.markdown("**Value**")}
).footnote(tr.markdown("See [the study](https://example.com)."))
```
