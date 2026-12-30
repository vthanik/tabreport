{{signature}}

## See also

- [`Report.page`](page.md) sets the font, lines and stripes of the whole table.
- [`journal`](journal.md) applies a complete style for journal articles.
- [Styling](../guide/styling.md) in the guide.

## Examples

### Style a row

```python
import polars as pl
import polars.selectors as cs
import tabreport as tr

scores = pl.DataFrame(
    {
        "country": ["Austria", "Belgium", "Chile", "All"],
        "2022": [1.5, -2.25, 3.0, 2.25],
        "2023": [4.0, None, 6.125, 10.125],
        "2024": [None, 8.5, -9.0, -0.5],
    }
)
report = tr.Report(scores)

report.style(rows={"country": "All"}, bold=True, border_top="0.5pt solid black")
```

A list selects several values, and a condition selects rows by calculation:

```python
report.style(rows={"country": ["Austria", "Chile"]}, italic=True).style(
    rows=pl.col("2022") < 0, color="firebrick"
)
```

With pandas, write the condition as a function: `rows=lambda df: df["2022"] < 0`.

### Format numbers and missing values

`format` takes a Python format string or a function. Both apply to whole columns:

```python
report.style(columns=["2022", "2023", "2024"], format=".1f", missing="n/a")
```

```python
report.style(columns="country", format=str.upper)
```

### Style cells by their own values

`cells` tests every value in the selected columns:

```python
report.style(cells=cs.numeric() < 0, color="red").style(
    cells=cs.numeric().is_null(), background="lightgray"
)
```

With pandas: `cells=lambda df: df[["2022", "2023"]] < 0`.

### Style the column labels and the title

```python
report.title("Scores").style(part="header", background="navy", color="white").style(
    part="title", align="left", font="Arial", font_size=12
)
```

### Draw borders

`"1pt"` is a solid, nearly black line. Add a line style and a color for another one:

```python
report.style(rows={"country": "All"}, border="1pt").style(
    rows={"country": "Belgium"}, border_bottom="1pt dashed navy"
)
```

The [guide](../guide/styling.md#borders) shows every line style.

### Set alignment, width and spacing

```python
report.style(columns="country", width=2, align="right").style(
    padding={"top": 3, "bottom": 3}
)
```

### Start the second line of a note under its text

`hanging` leaves the mark of a long note alone at the left:

```python
report.footnote(
    "[1] The values of 2024 are not final. They may change when all countries have sent their "
    "numbers, and the total changes with them."
).style(part="footnote", hanging=True)
```

### Indent rows

`indent_by` names a column of the data that holds the level of each row:

```python
events = tr.data.adverse_events().head(5)

tr.Report(events, columns={"term": "Class and term", "placebo": "Placebo"}).style(
    columns="term", indent_by="indent_level"
)
```

### Align different kinds of numbers separately

Without `align_by`, the numbers of a column share one decimal point. Here means and ranges are
aligned on their own:

```python
stats = pl.DataFrame(
    {
        "stat": ["Mean (SD)", "Range", "Mean (SD)", "Range"],
        "kind": ["mean", "range", "mean", "range"],
        "placebo": ["75.2 (8.59)", "52, 89", "124.6 (9.1)", "98, 151"],
    }
)

tr.Report(stats, columns=["stat", "placebo"]).style(
    columns="placebo", align="decimal", align_by="kind"
)
```

### When a property does not fit the part

```{.python .error}
report.style(part="title", width=3)
```
