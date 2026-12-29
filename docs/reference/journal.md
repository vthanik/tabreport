# `tr.journal`

{{signature}}

## See also

- [`.pipe()`](pipe.md) puts this look, or your own, into the chain.

## Examples

```python
import tabular_report as tr

(
    tr.Report(
        tr.data.demographics(),
        columns={
            "stat_label": "Characteristic",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
        },
    )
    .pipe(tr.journal)
    .title("Table 1. Baseline characteristics")
    .big_n({"placebo": 86, "drug_50": 96, "drug_100": 72})
    .groups("variable")
    .footnote("SD, standard deviation.")
)
```
