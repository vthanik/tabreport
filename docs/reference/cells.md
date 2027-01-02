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
report = tr.Report(
    scores, row_labels="country", columns=["y2022", "y2023"]
).column_headers({"y2022": "2022", "y2023": "2023"})

report.cells(rows="All", bold=True).cells(
    rows="Chile", columns="2023", background="gold"
)
```

A condition names a column of the data and its value. The column does not have to be printed. With several columns, all
conditions must hold:

```python
report.cells(rows={"level": 0}, bold=True).cells(
    rows={"level": 1, "y2022": ">0"}, italic=True
)
```

The first call finds "All". The second one finds Austria and Chile, because Belgium has -2.25 in 2022. All the signs are
in [Rows and columns](../guide/styling.md#rows-and-columns).

### Choose cells by their own number

```python
report.cells(when="<0", color="firebrick").cells(
    columns=["2022", "2023"], when=">=4", background="honeydew"
)
```

In a cell such as `53 (61.6)` stand several numbers. For a table that knows them, such as one of `tabsummary`, name the one
you mean:

```{.python .skip}
table.cells(when={"percent": ">=20"}, bold=True)
```

### Print another text

`when="missing"` finds the empty cells:

```python
report.cells(when="missing", text="NE")
```

A row that only names the indented rows below it, such as `Age` above `Mean` and `Median`, stays empty.

For all tables of a study, write this step in [your own theme](own_theme.md#a-text-for-every-empty-cell).

`when="zero"` finds the cells that count nobody, also `0 (0.0)`. For a data frame, name the columns too:

```python
races = tr.data.demographics().tail(4)

tr.Report(
    races, row_labels="stat_label", columns=["placebo", "drug_50"]
).column_headers({"placebo": "Placebo", "drug_50": "Drug 50"}).cells(
    columns=["Placebo", "Drug 50"], when="zero", text="0"
)
```

### Change the letters

Here the year 2023 is small and italic, and one cell is underlined:

```python
report.cells(columns="2023", italic=True, fontsize=8).cells(
    rows="Austria", columns="2022", underline=True
)
```

### Set width and alignment

`width=` is in inches, or text such as `"20mm"` or `"15%"`:

```python
report.cells(columns="2022", width=1.5, align="center")
```

A dictionary gives each column its own width, in one step. The other columns are as wide as they need:

```python
report.cells(width={"country": "40%", "2022": 1, "2023": 1})
```

`align="decimal"` puts the decimal points below each other. Columns of numbers have them so by default. In a file with the
font Arial, texts such as `75.2 (8.59)` are centred until you ask for it:

```{.python .pages}
age = tr.Report(
    tr.data.demographics().head(5),
    row_labels="stat_label",
    columns=["placebo", "drug_50"],
).column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})
arial = tr.Theme().font("Arial")

age.theme(arial).cells(columns="Placebo", align="decimal")
```

In the result, the decimal points of Placebo stand below each other, and each value of Drug 50 is centred.

### Keep each cell on one line

A long text breaks into two lines if its column is too narrow. `wrap=False` makes the column wide enough. Here the second
table has it:

```python
reasons = pd.DataFrame(
    {"subject": ["101", "102"], "reason": ["Moved to another city", "Lack of efficacy"]}
)
listing = tr.Report(reasons).cells(columns="subject", width=1).page(width="2.3in")

listing
```

```python
listing.cells(columns="reason", wrap=False)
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
