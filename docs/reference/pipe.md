{{signature}}

## See also

- [`journal`](journal.md) is a ready-made function for `pipe()`.
- [One look for all tables](../guide/house-style.md) in the guide.

## Examples

### Share a house style

Apply the style first, so that later methods can still override it:

```python
import tabular_report as tr


def house_style(report):
    return report.page(font="Arial", font_size=9, lines="frame").style(
        part="header", background="#e8eef6"
    )


report = tr.Report(tr.data.demographics(), columns=["stat_label", "placebo", "drug_50"])

report.pipe(house_style).title("Demographics")
```

### Pass arguments to the function

```python
def add_source(report, study, draft=False):
    report = report.footnote(f"Source: study {study}.")
    return report.footnote("Draft.") if draft else report


report.pipe(add_source, "ABC-123", draft=True)
```

### When the function returns nothing

```{.python .error}
def forgot_return(report):
    report.title("Demographics")


report.pipe(forgot_return)
```
