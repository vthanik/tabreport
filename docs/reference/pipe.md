{{signature}}

## See also

- [`Theme`](own_theme.md) holds a look for all tables.
- [One look for all tables](../guide/house-style.md#a-function-of-your-own) in the guide.

## Examples

### Add the same steps to all tables

```python
import tabreport as tr

demo = tr.data.demographics().head(5)
report = tr.Report(
    demo, row_labels="stat_label", columns=["placebo", "drug_50"]
).column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})


def add_source(report, study, draft=False):
    report = report.add_footnote(f"Source: study {study}.")
    return report.page_footer(left="Draft") if draft else report


report.pipe(add_source, "ABC-123").title("Age")
```

What stands behind the function goes to it, also by name. Here it prints "Draft" in the margin:

```{.python .pages}
report.pipe(add_source, "ABC-123", draft=True)
```

### When the function returns nothing

```{.python .error}
def forgot_return(report):
    report.title("Demographics")


report.pipe(forgot_return)
```
