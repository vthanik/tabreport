{{signature}}

## See also

- [`Report.row_labels`](row_labels.md) sets the heading above the row labels.
- [Headings and numbers of subjects](../guide/headings.md) in the guide.

## Examples

### Choose, order and name the columns

```python
import tabreport as tr

demo = tr.data.demographics().head(5)
report = tr.Report(demo, row_labels="stat_label").column_headings(
    {"drug_50": "Drug 50", "placebo": "Placebo"}
)
report
```

A later call changes only the headings that it names:

```python
report.column_headings({"placebo": "Placebo\n(all sites)"})
```

### Put a heading over several columns

```python
report = tr.Report(demo, row_labels="stat_label").column_headings(
    {"placebo": "Placebo", "Active drug": {"drug_50": "50 mg", "drug_100": "100 mg"}}
)
report
```

### Print the numbers of subjects

`n=` takes the numbers by the printed heading:

```python
report.column_headings(n={"Placebo": 86, "50 mg": 96, "100 mg": 72})
```

A heading over several columns can have the number. `n_text=` is the text around it, and `{n}` the place of the number:

```python
report.column_headings(n={"Placebo": 86, "Active drug": 168}, n_text="N={n}")
```

### Print other numbers on each page

With `pages=`, write the value of the page first, here for women and for men:

```python
pressure = tr.data.blood_pressure_by_sex().query("paramcd == 'SYSBP'").groupby("sex").head(4)

tr.Report(pressure, row_labels="stat_label", pages="sex").column_headings(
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
subject data, are in [Headings and numbers of subjects](../guide/headings.md#all-the-ways).

### Change the look

Without `columns=` the look is for all headings. They are bold by default, so `bold=False` makes them plain:

```python
report.column_headings(bold=False, underline=True, fontsize=9)
```

`columns=` chooses a heading, by its text or by the name of the column:

```python
report.column_headings(columns="Active drug", color="navy", italic=True).column_headings(
    columns="placebo", background="#e8eef6"
)
```

### Move the headings

`align=` moves a heading to the left, the middle or the right of its column. `valign=` is for a heading that has fewer
lines than the others: at the `"top"`, in the `"middle"` or at the `"bottom"`, where it stands without this word:

```python
tr.Report(demo, row_labels="stat_label").column_headings(
    {"placebo": "Placebo", "drug_50": "Drug 50\nonce a day\nfor 24 weeks"},
    align="left",
    valign="top",
)
```

### Print no headings

The table starts with its first row:

```python
report.column_headings(visible=False)
```

### When a heading has no number

```{.python .error}
report.column_headings(n={"Placebo": 86})._repr_html_()
```
