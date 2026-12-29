# Colours, borders and fonts

`.style()` answers two questions: **which cells**, and **how they look**.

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

report = tr.Report(scores).style(columns=["2022", "2023", "2024"], format=".1f")
report
```

## Rows and columns

```python
report.style(rows={"country": "All"}, bold=True, border_top="0.5pt solid black").style(
    rows={"country": "Chile"}, columns="2023", background="gold"
)
```

A row can also be picked by a condition. It is worked out on the data of the report, so it
always hits the right rows:

=== "Polars"

    ```python
    report.style(rows=pl.col("2022") > 2, color="seagreen")
    ```

=== "pandas"

    ```{.python .skip}
    report.style(rows=lambda df: df["2022"] > 2, color="seagreen")
    ```

## Cells by their own value

`cells=` looks at many columns at once. Here, every negative number becomes red and every
empty cell grey:

=== "Polars"

    ```python
    (
        report.style(cells=cs.numeric() < 0, color="crimson").style(
            cells=cs.numeric().is_null(), background="gainsboro"
        )
    )
    ```

=== "pandas"

    ```{.python .skip}
    years = ["2022", "2023", "2024"]
    (
        report.style(cells=lambda df: df[years] < 0, color="crimson").style(
            cells=lambda df: df[years].isna(), background="gainsboro"
        )
    )
    ```

!!! tip "One column by the values of another"

    To colour one column by the values of **another**, use `rows=` together with `columns=`.

## Other parts of the table

```python
(
    report.title("Points by country")
    .style(part="header", background="darkslategray", color="white")
    .style(part="title", align="left", font_size=12)
    .style(part="table", border="1pt solid darkslategray")
)
```

The parts are `header`, `group`, `section`, `title`, `footnote`, `page_header`,
`page_footer` and `table`.

## Borders

A border is text with up to three words, in any order:

| Word | You can write | If you leave it out |
|---|---|---|
| How thick | a number and `pt`, such as `1pt` or `1.5pt` | `0.5pt` |
| What kind | `solid`, `dashed`, `dotted`, `double` or `dashdot` | `solid` |
| Which colour | a name such as `navy`, or `#1f4e79` | nearly black, `#212529` |

So `"1pt"` alone is a solid, nearly black line of 1 point. This table draws below each row the
line that the row names:

```python
import pandas as pd

lines = {
    "1pt": "1 point, solid, nearly black",
    "navy": "half a point, solid, navy",
    "dashed": "half a point, dashed, nearly black",
    "2pt navy": "2 points, solid, navy",
    "1pt dotted crimson": "1 point, dotted, crimson",
    "2pt double seagreen": "2 points, double, seagreen",
}
table = pd.DataFrame({"write": lines.keys(), "get": lines.values()})

sample = tr.Report(table, columns={"write": "You write", "get": "You get"})
for line in lines:
    sample = sample.style(rows={"write": line}, border_bottom=line)
sample
```

!!! note "What a point is"

    A point is 1/72 of an inch, about a third of a millimetre.

`border=` draws all four sides of
a cell, and `border_top=`, `border_bottom=`, `border_left=` and `border_right=` one side:

```python
report.style(columns="2024", border_left="1pt double seagreen").style(
    rows={"country": "Belgium"}, border_bottom="0.5pt dashed gray"
)
```

`"none"` takes a line away, also one that the table has by itself:

```python
report.page(lines={"top": "none", "bottom": "1.5pt"})
```

## Space around the text

`padding=` is the space between the text and the sides of its cell, in points. One number is
for all four sides:

```python
report.style(padding=6)
```

A dictionary changes only the sides that you name. Here every row gets more height, and the
last row even more above it:

```python
report.style(padding={"top": 3, "bottom": 3}).style(
    rows={"country": "All"}, padding={"top": 12}
)
```

If you say nothing, a cell has 5.4 points at the left and right and none above and below. The
column labels have 3 points above and below. Padding for all cells at the left or right also
moves the column labels, so they stay above their columns. `part="header"` changes the labels
alone.

## If two styles speak about one cell

The later one wins, and only for what it names. What you leave out stays as it is.

```python
report.style(bold=True, color="navy").style(columns="2022", color="crimson", bold=False)
```
