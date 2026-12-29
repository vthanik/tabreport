{{signature}}

## See also

- [`journal`](journal.md) is a finished look.
- [Styling](../guide/styling.md) in the guide.
- [Add a blank line](../guide/groups.md#add-a-blank-line) between groups of rows.

## Examples

Rows, columns and formats:

```python
import polars as pl
import polars.selectors as cs
import tabular_report as tr

scores = pl.DataFrame(
    {
        "country": ["Austria", "Belgium", "Chile", "All"],
        "2022": [1.5, -2.25, 3.0, 2.25],
        "2023": [4.0, None, 6.125, 10.125],
        "2024": [None, 8.5, -9.0, -0.5],
    }
)

(
    tr.Report(scores)
    .style(columns=["2022", "2023", "2024"], format=".1f", missing="n/a")
    .style(rows={"country": "All"}, bold=True, border_top="0.5pt solid black")
)
```

Cells by their own values, in all number columns with one step:

```python
(
    tr.Report(scores)
    .style(cells=cs.numeric() < 0, color="red")
    .style(cells=cs.numeric().is_null(), background="lightgray")
)
```

With pandas, give `cells=` a function: `cells=lambda df: df[["2022", "2023"]] < 0`.

More space above and below the text, in points:

```python
tr.Report(scores).style(padding={"top": 3, "bottom": 3})
```

The column headers:

```python
tr.Report(scores).style(part="header", background="navy", color="white")
```

A box around each cell of a row. `"1pt"` alone is a solid, nearly black line, and
`"1pt dashed navy"` also says the kind and the colour. The
[guide](../guide/styling.md#borders) shows them all:

```python
tr.Report(scores).style(rows={"country": "All"}, border="1pt").style(
    rows={"country": "Belgium"}, border_bottom="1pt dashed navy"
)
```
