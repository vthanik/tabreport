{{signature}}

## See also

- [`Report.row_labels`](row_labels.md) sets the look and the width of the row labels.
- [Column headers and numbers of subjects](../guide/labels.md) in the guide.

## Examples

### Name the columns

`columns=` of `tr.Report()` chooses and orders the columns. This step sets the text above them:

```python
import tabreport as tr

demo = tr.data.demographics().head(5)
report = tr.Report(
    demo, row_labels="stat_label", columns=["drug_50", "placebo"]
).column_headers({"drug_50": "Drug 50", "placebo": "Placebo"})
report
```

A later call changes only the headers that it names:

```python
report.column_headers({"placebo": "Placebo\n(all sites)"})
```

### Put a header over several columns

```python
report = tr.Report(
    demo, row_labels="stat_label", columns=["placebo", "drug_50", "drug_100"]
).column_headers(
    {"placebo": "Placebo", "Active drug": {"drug_50": "50 mg", "drug_100": "100 mg"}}
)
report
```

### `n=`: print the numbers of subjects

`n=` takes the numbers by the printed header. Without `n_text=` they look like "N=86":

```python
report.column_headers(n={"Placebo": 86, "50 mg": 96, "100 mg": 72})
```

A header over several columns can have the number:

```python
report.column_headers(n={"Placebo": 86, "Active drug": 168})
```

### `n_text=`: write N in another way

`n_text=` is the text with the number. `{n}` is the place of the number.

| You want | You write |
|---|---|
| N=86 | nothing, this is the default |
| (N=86) | `n_text="(N={n})"` |
| N = 86 | `n_text="N = {n}"` |
| n=86 | `n_text="n={n}"` |
| 86 subjects | `n_text="{n} subjects"` |
| *N* = 86 | `n_text=tr.markdown("*N* = {n}")` |
| Another text for one column only | `columns="Placebo", n_text="all {n}"` |
| Placebo (N=86) on one line | `{"placebo": "Placebo (N={n})"}` |
| No number | `n=False` |

The examples below start from this table:

```python
counted = report.column_headers(n={"Placebo": 86, "50 mg": 96, "100 mg": 72})
counted
```

N = 86, without brackets:

```python
counted.column_headers(n_text="N = {n}")
```

n=86, with a small letter:

```python
counted.column_headers(n_text="n={n}")
```

86 subjects, in words:

```python
counted.column_headers(n_text="{n} subjects")
```

N in italics, as many journals want it:

```python
counted.column_headers(n_text=tr.markdown("*N* = {n}"))
```

With `columns=`, the text is only for the columns that you name:

```python
counted.column_headers(columns="Placebo", n_text="all {n}")
```

To print the name and the number on one line, write `{n}` in the header itself. This column then has no other line with N:

```python
counted.column_headers({"placebo": "Placebo (N={n})"})
```

`n=False` prints no number. With `columns=` it is only for the columns that you name:

```python
counted.column_headers(n=False)
```

For the same text in all your tables, write it once in a [theme](own_theme.md):

```python
ours = tr.Theme().column_headers(n_text="N = {n}")
counted.theme(ours)
```

A theme can also print no number in any table. A table that says `n=` or `n_text=` itself still prints it. So this is
for tables that bring their numbers with them, such as those of [`tabsummary`](https://github.com/vthanik/tabsummary):

```{.python .skip}
import pandas as pd
import tabreport as tr
import tabsummary as ts

adsl = pd.DataFrame(
    {
        "id": [1, 2, 3, 4, 5],
        "arm": ["Drug", "Drug", "Drug", "Placebo", "Placebo"],
        "sex": ["F", "F", "M", "F", "M"],
    }
)
table = ts.subject_data(adsl, id="id", by="arm").table().add_count("sex")

no_numbers = tr.Theme().column_headers(n=False)
print(table.theme(no_numbers))
```

```text
───────────────────────
       Drug    Placebo
sex   n (%)     n (%)
───────────────────────
F    2 (66.7)  1 (50.0)
M    1 (33.3)  1 (50.0)
───────────────────────
```

The number beside a name, such as "Women (N=53)" inside the table or "Drug (N=96)" above a page, takes the same text and
gets brackets: with `n_text="N = {n}"` it is "Women (N = 53)". `n=False` does not remove the numbers inside the table,
because they are the 100% of the rows below them. [`.row_groups()`](row_groups.md) changes or removes only these numbers.

### Print other numbers on each page

With `pages=`, write the value of the page first, here for women and for men:

```python
pressure = (
    tr.data.blood_pressure_by_sex().query("paramcd == 'SYSBP'").groupby("sex").head(4)
)

tr.Report(
    pressure, row_labels="stat_label", pages="sex", columns=["placebo", "drug_50"]
).column_headers(
    {"sex": "Sex", "placebo": "Placebo", "drug_50": "Drug 50"},
    n={
        ("F", "Placebo"): 53,
        ("F", "Drug 50"): 55,
        ("M", "Placebo"): 33,
        ("M", "Drug 50"): 41,
    },
)
```

`("all", "Placebo"): 86` prints the same number on every page. All ways to give the numbers, also counted from your
subject data, are in [Column headers and numbers of subjects](../guide/labels.md#all-the-ways).

### Change the look

Without `columns=` the look is for all column headers. They are bold by default, so `bold=False` makes them plain:

```python
report.column_headers(bold=False, underline=True, fontsize=9)
```

`columns=` chooses a header, by its text or by the name of the column:

```python
report.column_headers(columns="Active drug", color="navy", italic=True).column_headers(
    columns="placebo", background="#e8eef6"
)
```

### Move the column headers

`align=` moves a header to the left, the middle or the right of its column. `valign=` is for a header that has fewer
lines than the others: at the `"top"`, in the `"middle"` or at the `"bottom"`, where it stands without this word:

```python
tr.Report(demo, row_labels="stat_label", columns=["placebo", "drug_50"]).column_headers(
    {"placebo": "Placebo", "drug_50": "Drug 50\nonce a day\nfor 24 weeks"},
    align="left",
    valign="top",
)
```

### Print no column headers

The table starts with its first row:

```python
report.column_headers(visible=False)
```

### When a header has no number

```{.python .error}
report.column_headers(n={"Placebo": 86})._repr_html_()
```

A header with `{n}` needs a number too:

```{.python .error}
report.column_headers({"placebo": "Placebo (N={n})"})._repr_html_()
```
