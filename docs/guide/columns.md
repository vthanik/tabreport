# Columns and numbers

[`columns=`](../reference/report.md) says which columns are printed, and in which order.
[`row_labels=`](../reference/report.md) names the column that says what each row is, and
[`.column_headers()`](../reference/column_headers.md) sets the text above a column.

```python
import pandas as pd
import tabreport as tr

shops = pd.DataFrame(
    {
        "shop": ["Graz", "Linz", "Vienna"],
        "visitors": [1204, 987, 15310],
        "change": [0.052, -0.013, None],
        "rating": [4.25, 3.9, 4.5],
        "id": [17, 21, 3],
    }
)

(
    tr.Report(shops, row_labels="shop", columns=["visitors", "rating"])
    .column_headers({"visitors": "Visitors", "rating": "Rating"})
    .row_labels(header="Shop")
)
```

- Without `columns=` every column is printed, in the order of the data.
- A column without a header is printed under its own name.
- If your pandas data frame has labels in `df.attrs["labels"]`, a dictionary such as
  `{"visitors": "Visitors in 2026"}`, they are the headers until you write others.

Print the report to see which columns you left out:

```python
print(tr.Report(shops, row_labels="shop", columns=["visitors"]))
```

Without `row_labels=`, all columns are treated alike, as in a [listing](groups.md#a-listing).

## Column headers with two lines

`\n` starts a new line. Spaces at the start of a line are kept, so a header can show the
levels of its column.

```python
tr.Report(shops, row_labels="shop", columns=["visitors"]).column_headers(
    {"visitors": "Visitors\nin 2026"}
).row_labels(header="City\n  Shop")
```

A long header breaks into two lines if the page has room, else into three or four. If you break it
yourself with `\n`, each of your lines stays whole.

## Decimals

[`.precision()`](../reference/precision.md) takes the same text as Python's own `format()`:

| You write | The value | Is printed as |
|---|---|---|
| `",.2f"` | `1204.5` | `1,204.50` |
| `".1f"` | `4.25` | `4.3` |
| `".1%"` | `0.052` | `5.2%` |

It can also be a function that gets one value and gives back the text.

```python
report = (
    tr.Report(shops, row_labels="shop", columns=["visitors", "change"])
    .column_headers({"visitors": "Visitors", "change": "Change"})
    .precision(",.0f", columns="visitors")
    .precision(lambda x: f"{x:+.1%}", columns="change")
    .cells(columns="change", when="missing", text="new shop")
)
report
```

Without `.cells(when="missing", text=...)`, an empty cell stays empty.

!!! note "How a half is rounded"

    Away from zero, as in SAS: `".2f"` turns 0.125 into 0.13. Python alone gives 0.12.

Each laboratory test can have its own decimals. Choose the rows by a column of your data, which does not have to be
printed:

```python
lab = pd.DataFrame(
    {
        "PARAMCD": ["K", "K", "ALB", "ALB"],
        "label": ["Potassium, mean", "Potassium, SD", "Albumin, mean", "Albumin, SD"],
        "placebo": [4.2391, 0.4415, 40.218, 2.9037],
    }
)

(
    tr.Report(lab, row_labels="label", columns=["placebo"])
    .column_headers({"placebo": "Placebo"})
    .precision(".2f", rows={"PARAMCD": "K"})
    .precision(".1f", rows={"PARAMCD": "ALB"})
)
```

## Line up the decimal points

Numbers are lined up without asking, also in columns of text such as `75.2 (8.59)`. In Courier New and on a screen
their decimal points stand below each other. In Arial and Times New Roman each value is centred, because
`120 [107, 138]` below `22.9 (5.0)` looks there as if it had slipped to the right.
With `.theme("journal")` the brackets stand below each other.

If you want something else, say it:

```python
report.cells(columns="visitors", align="right")
```

`align="decimal"` lines the numbers up in every font. In Courier New all characters have the same width, so this is
exact. In other fonts a number with a minus sign or a `<` can stand up to about half a millimetre beside the others.

## Widths

A column is as wide as its longest text. If the table does not fit on the page, text columns
are wrapped. Numbers, and a date with its time, are wrapped last.
If the table is still too wide, it [goes on on the next page](pages.md#a-table-that-is-too-wide).

Words stay whole. Only a word that has no room on a whole page, such as a long link or the path of a file, goes on in
the next line, so that no column is lost.

You can also set a width yourself, in inches or as text such as `"40mm"` or `"15%"`, a share of the width between
the margins:

```python
report.row_labels(width=2.5).cells(columns=["visitors", "change"], width="15%")
```

For several widths, name each column once: `.cells(width={"visitors": "15%", "change": 1.2})`.

A width that you set is always used. If it is smaller than the longest word of the column, that word
is broken over two lines, so choose a larger one.

`wrap=False` keeps the text of a column on one line, for example `.row_labels(wrap=False)`.
Other columns are wrapped first.

`.page(width="100%")` makes the table as wide as the page.

## Hide rows and columns

```python
report.cells(rows="Linz", visible=False)
```

`.cells(columns="change", visible=False)` hides a column.

## Print another word

[`.replace_text()`](../reference/replace_text.md) changes a text wherever it stands in the table. The text above a column has its own step,
`.column_headers()`:

```python
report.replace_text({"Graz": "Graz (new)"}).column_headers({"change": "Change since 2025"})
```
