# Columns and numbers

`tr.Report(data, columns=...)` decides which columns are printed, in which order, and under
which label.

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

tr.Report(shops, columns={"shop": "Shop", "visitors": "Visitors", "rating": "Rating"})
```

- A **dictionary** gives names and labels.
- A **list** prints the names as they are in the data: `columns=["shop", "visitors"]`.
- **Nothing** prints every column.

If your pandas data frame has labels in `df.attrs["labels"]`, a dictionary such as
`{"visitors": "Visitors in 2026"}`, they are used in the last two cases.

Print the report to see which columns you left out:

```python
print(tr.Report(shops, columns=["shop", "visitors"]))
```

## Labels with two lines

`\n` starts a new line. Spaces at the start of a line are kept, so a label can show the
levels of its column.

```python
tr.Report(shops, columns={"shop": "City\n  Shop", "visitors": "Visitors\nin 2026"})
```

## Number formats

`format=` takes the same text as Python's own `format()`:

| You write | The value | Is printed as |
|---|---|---|
| `",.2f"` | `1204.5` | `1,204.50` |
| `".1f"` | `4.25` | `4.2` |
| `".1%"` | `0.052` | `5.2%` |

It can also be a function that gets one value and gives back the text.

```python
report = (
    tr.Report(
        shops, columns={"shop": "Shop", "visitors": "Visitors", "change": "Change"}
    )
    .style(columns="visitors", format=",.0f")
    .style(columns="change", format=lambda x: f"{x:+.1%}", missing="new shop")
)
report
```

`missing=` is the text for an empty cell. Without it, the cell stays empty.

!!! note "How a half is rounded"

    `".2f"` turns 0.125 into 0.12, as everywhere in Python. SAS gives 0.13. If your numbers
    must match SAS, round them before you make the table.

## Line up the decimal points

Columns of numbers are lined up without asking. So are columns of text that you name in
[`.show_n()`](../reference/show_n.md), if the font is Courier New or the system font of a screen.
Other columns of text need `align="decimal"`:

```python
lab = pd.DataFrame(
    {"test": ["Sodium", "Albumin"], "mean": ["139.2 (2.9)", "4.1 (0.35)"]}
)

tr.Report(lab, columns={"test": "Test", "mean": "Mean (SD)"}).style(
    columns="mean", align="decimal"
)
```

All rows of a column line up together. If you use [`.groups()`](../reference/groups.md), the
brackets of `2 (2.8)` and `12 (14.0)` stand in one place in all groups. Only a group whose first
numbers have other decimals, such as `4.25 (0.425)` below `140 (3.2)`, lines up by itself.

Lining up is not right if the rows hold different things: the
`-` of `52 - 89` has nothing to do with the bracket of `75.2 (8.59)`. Add a column that says what
each row holds, and name it in `align_by=`. Rows with the same word line up, and the others do
not disturb them. The column itself is not printed:

```python
age = pd.DataFrame(
    {
        "label": [
            "Age, mean (SD)",
            "Age, min - max",
            "Weight, mean (SD)",
            "Weight, min - max",
        ],
        "kind": ["mean", "range", "mean", "range"],
        "placebo": ["75.2 (8.59)", "52 - 89", "162.8 (12.77)", "134.0 - 186.2"],
    }
)

tr.Report(age, columns={"label": "", "placebo": "Placebo"}).style(
    columns="placebo", align="decimal", align_by="kind"
)
```

`align_by=` is for whole columns.

### Center the values in Arial and other fonts

In Arial and Times New Roman, `120 [107, 138]` below `22.9 (5.0)` looks as if it had slipped to the
right when the first numbers are lined up. So `align="auto"` lines the numbers up in Courier New
and in the system font of a screen, and centers each value in the other fonts. It is the default for the columns in `.show_n()`:

```python
tr.Report(age, columns={"label": "", "placebo": "Placebo"}).style(
    columns="placebo", align="auto"
).page(font="Times New Roman")
```

Stars such as `**` hang behind the centered value. To line up the numbers in every font, write
`align="decimal"`.

Numbers are lined up with spaces. In Courier New all characters have the same width, so this is
exact. In Arial and Times New Roman a digit is as wide as two spaces, but a minus sign or a `<` is
not a whole number of spaces. Numbers in such a row can stand up to about half a millimeter beside the
others.

## Widths

A column is as wide as its longest text. If the table does not fit on the page, text columns
are wrapped. Numbers, and a date with its time, are wrapped last.

A word is never broken to make a table fit. If the longest words need more room than the page has,
you get a warning, and the table runs over the right margin. See
[a table that is too wide](pages.md#a-table-that-is-too-wide) for what you can do.

A long label breaks into two lines if the page has room, else into three or four. If you break it
yourself with `\n`, each of your lines stays whole:

```python
visits = pd.DataFrame({"id": ["01-701"], "day": ["2026-04-07"], "well": ["2026-04-19"]})

tr.Report(
    visits,
    columns={
        "id": "Subject",
        "day": "Day of the\nfirst visit",
        "well": "First day on which the subject felt well",
    },
)
```

You can also set a width yourself, in inches or in percent of the width between the margins:

```python
report.style(columns="shop", width=2.5).style(
    columns=["visitors", "change"], width="15%"
)
```

A width that you set is always used. If it is smaller than the longest word of the column, that word
is broken over two lines, so choose a larger one.

`wrap=False` keeps the text of a column on one line, for example `.style(columns="shop", wrap=False)`.
Other columns are wrapped first.

`.page(full_width=True)` makes the table as wide as the page.
