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

A border is text: how thick, what kind, which colour. You can leave parts of it out.

```python
report.style(columns="2024", border_left="1pt double seagreen").style(
    rows={"country": "Belgium"}, border_bottom="0.5pt dashed gray"
)
```

## If two styles speak about one cell

The later one wins, and only for what it names. `None` takes a setting back.

```python
report.style(bold=True, color="navy").style(columns="2022", color="crimson", bold=None)
```
