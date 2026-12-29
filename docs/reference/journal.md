{{signature}}

## See also

- [`Report.pipe`](pipe.md) applies this style, or your own, in a chain.
- [`Report.page`](page.md) and [`Report.style`](style.md) change single settings.

## Examples

```python
import tabular_report as tr

report = tr.Report(
    tr.data.demographics(),
    columns={
        "stat_label": "Characteristic",
        "placebo": "Placebo",
        "drug_50": "Drug 50",
        "drug_100": "Drug 100",
    },
)

(
    report.pipe(tr.journal)
    .title("Table 1. Baseline characteristics")
    .show_n({"placebo": 86, "drug_50": 96, "drug_100": 72})
    .groups("variable")
    .footnote("SD, standard deviation.")
)
```

A later method overrides the style:

```python
report.pipe(tr.journal).page(font="Arial", font_size=9).groups("variable")
```
