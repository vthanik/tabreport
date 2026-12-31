{{signature}}

## See also

- [`Report.cells`](cells.md) changes the look or the text of cells.
- [Decimals](../guide/columns.md#decimals) in the guide.

## Examples

### Set the decimals of columns

```python
import pandas as pd
import tabreport as tr

lab = pd.DataFrame(
    {
        "PARAMCD": ["K", "K", "ALB", "ALB"],
        "label": ["Potassium, mean", "Potassium, SD", "Albumin, mean", "Albumin, SD"],
        "placebo": [4.125, 0.4415, 40.25, 2.9037],
        "drug": [4.2035, 0.3921, 41.02, 3.1174],
    }
)
report = tr.Report(lab, row_labels="label").column_headings(
    {"placebo": "Placebo", "drug": "Drug"}
)

report.precision(".2f")
```

### Each laboratory test has its own

```python
report.precision(".2f", rows={"PARAMCD": "K"}).precision(
    ".1f", rows={"PARAMCD": "ALB"}
)
```

### Text around the number, or a function

```python
report.precision("{:.1f} units", columns="Placebo").precision(
    lambda value: f"{value:.0f}" if value >= 10 else f"{value:.2f}", columns="Drug"
)
```

### A table of tabsummary

It knows the numbers behind its cells, so you name the statistic:

```{.python .skip}
table.precision(mean=".2f", sd=".3f")
```

### When a column holds text

```{.python .error}
report.precision(".1f", columns="label")._repr_html_()
```
