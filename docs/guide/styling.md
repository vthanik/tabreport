# Colours, lines and fonts

[`.cells()`](../reference/cells.md) answers two questions: **which cells**, and **how they look**.

```python
import pandas as pd
import tabreport as tr

scores = pd.DataFrame(
    {
        "country": ["Austria", "Belgium", "Chile", "All"],
        "level": [1, 1, 1, 0],
        "2022": [1.5, -2.25, 3.0, 2.25],
        "2023": [4.0, None, 6.125, 10.125],
        "2024": [None, 8.5, -9.0, -0.5],
    }
)

report = (
    tr.Report(scores, row_labels="country", columns=["2022", "2023", "2024"])
    .precision(".1f")
)
report
```

## Rows and columns

`rows=` takes the printed text of a row, and `columns=` the name or the header of a column. With both, the look is for
the cell where they meet:

```python
report.cells(rows="All", bold=True).cells(
    rows="Chile", columns="2023", background="gold"
)
```

A condition chooses rows by any column of your data, also one that is not printed. Here it is `level`:

```python
report.cells(rows={"level": 0}, bold=True, background="honeydew")
```

| Condition | Which rows |
|---|---|
| `{"SEX": "F"}` | the value is F |
| `{"SEX": ["F", "U"]}` | the value is one of these |
| `{"day": ">=2"}` | the number is 2 or higher. Also `>`, `<`, `<=` and `!=` |
| `{"race": None}` | the value is missing. The opposite is `"not missing"` |
| `{"SEX": "F", "day": 1}` | both hold |

## Cells by their own value

`when=` looks at each cell by itself. Here, every negative number becomes red and every
empty cell grey:

```python
report.cells(when="<0", color="crimson").cells(when="missing", background="gainsboro")
```

If a cell holds several numbers, such as `7 (13.2)`, say which one is meant. A table of
[`tabsummary`](https://github.com/vthanik/tabsummary) knows its numbers: `when={"percent": ">=20"}`. In a data frame of
your own, keep the number in a column of its own, and choose the rows by it:

```python
events = pd.DataFrame(
    {
        "term": ["Headache", "Rash"],
        "drug": ["17 (17.7)", "24 (25.0)"],
        "percent": [17.7, 25.0],
    }
)

(
    tr.Report(events, row_labels="term", columns=["drug"])
    .column_headers({"drug": "Drug"})
    .cells(rows={"percent": ">=20"}, columns="drug", bold=True, color="firebrick")
)
```

| `when=` | Which cells |
|---|---|
| `">=160"` | the number in the cell is 160 or higher |
| `"zero"` | a count of nobody: `0`, `0 (0)` or `0 (0.0)`. Never a minimum of 0 |
| `"missing"` | an empty cell. The opposite is `"not missing"` |

`text=` prints other words there, for example `.cells(columns="drug", when="zero", text="0")`.

A table of `tabsummary` knows which of its numbers are counts. A data frame does not say that, so name the columns or the
rows that hold them. In a column with decimals, such as 1.5 and 0.0, no number is a count.

## Other parts of the table

Each part has its own step, and all of them take the same parameters: `bold=`, `italic=`, `underline=`, `color=`,
`background=`, `fontsize=` and `align=`.

```python
(
    report.title("Points by country", align="left", fontsize=12)
    .column_headers(background="darkslategray", color="white")
    .row_labels(header="Country")
    .row_labels(bold=True)
)
```

To change one header, name it: `.column_headers(columns="2023", color="navy")`.

## Lines

A table has three lines: above the column headers, below them, and below the table.
[`.borders()`](../reference/borders.md) names a line by its place.

```python
report.borders("below column headers", linestyle="double").borders(
    "below table", linewidth=1.5, color="seagreen"
)
```

| Place | Which line |
|---|---|
| `"above column headers"`, `"below column headers"`, `"below table"` | the three lines of every table |
| `"between column headers"` | below a header that stands over several columns |
| `"between row groups"` | between two blocks of rows, as in the theme `"fda"` |
| `"between rows"`, `"between columns"` | between all rows, or all columns |
| `"above footnotes"` | above the footnotes |
| `"left"`, `"right"` | at the sides of the table |
| `"around"`, `"all"` | around the table, or around every cell |

With `rows=` or `columns=`, the line belongs to these cells. The places are then `"above"`, `"below"`, `"left"`,
`"right"` and `"around"`:

```python
report.borders("above", rows="All").borders(
    "left", columns="2024", linestyle="dotted", color="gray"
)
```

- `visible=False` removes a line. Without a place, all lines go: `.borders(visible=False)`.
- `linestyle=` is `"solid"`, `"dashed"`, `"dotted"`, `"double"` or `"dashdot"`, and `linewidth=` a number of points,
  as in matplotlib. A point is about a third of a millimetre.

## Fonts

The font belongs to the theme, because one table has one font:

```python
report.theme(tr.Theme().font("Arial", fontsize=9))
```

[One look for all tables](house-style.md) shows how to use one theme for all tables of a study.
[Fonts](files.md#fonts) says which fonts each kind of file can hold.

## If two steps speak about one cell

The later one wins, and only for what it names. What you leave out stays as it is.

```python
report.cells(bold=True, color="navy").cells(columns="2022", color="crimson", bold=False)
```
