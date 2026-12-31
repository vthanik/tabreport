{{signature}}

## See also

- [`Report.precision`](precision.md) sets the decimals.
- [`Report.borders`](borders.md) draws lines.
- [Colours, lines and fonts](../guide/styling.md) in the guide.

## Examples

### Choose rows and columns

```python
import pandas as pd
import tabreport as tr

scores = pd.DataFrame(
    {
        "country": ["Austria", "Belgium", "Chile", "All"],
        "level": [1, 1, 1, 0],
        "y2022": [1.5, -2.25, 3.0, 2.25],
        "y2023": [4.0, None, 6.125, 10.125],
    }
)
report = tr.Report(scores, row_labels="country").column_headings(
    {"y2022": "2022", "y2023": "2023"}
)

report.cells(rows="All", bold=True).cells(
    rows="Chile", columns="2023", background="gold"
)
```

A condition can use a column that is not printed:

```python
report.cells(rows={"level": 0}, bold=True)
```

### Choose cells by their own number

```python
report.cells(when="<0", color="firebrick").cells(
    columns=["2022", "2023"], when=">=4", background="honeydew"
)
```

### Print another text

```python
report.cells(when="missing", text="NE")
```

### Set width and alignment

```python
report.cells(columns="2022", width=1.5, align="center")
```

### Hide rows, columns or a cell

```python
report.cells(rows="Belgium", visible=False).cells(
    rows="Austria", columns="2023", visible=False
)
```

### When a row does not exist

```{.python .error}
report.cells(rows="Belgum", bold=True)._repr_html_()
```
