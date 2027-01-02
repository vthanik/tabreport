{{signature}}

{{theme}}

## See also

- [`Report.theme`](theme.md) gives a report its theme.
- [Your own theme](../guide/house-style.md#your-own-theme) in the guide.

## Examples

### Write it once for all tables

```python
import tabreport as tr

ours = (
    tr.Theme("journal")
    .font("Arial", fontsize=9)
    .column_headers(background="#e8eef6")
    .page(size="a4")
)

demo = tr.data.demographics().head(5)
report = tr.Report(demo, row_labels="stat_label", columns=["placebo"]).column_headers(
    {"placebo": "Placebo"}
)

report.theme(ours)
```

### A footnote for every table

The footnote of a theme stands in every table with this theme, below the footnotes of the table itself. `{program}` is the
name of the Python file and `{datetime}` the time of `.save()`, the same in all files. If the table has the same footnote
itself, it prints once:

```python
company = tr.Theme().add_footnote("Program: {program}, {datetime} UTC")

report.add_footnote("Source: the public CDISC pilot study.").theme(company)
```

`.replace_text()` takes it away from one table: `.replace_text({"Program: {program}, {datetime} UTC": ""})`.

### One list of abbreviations

Write the abbreviations of the whole study once. A table prints only those that stand in its titles, labels, cells or
footnotes. This table has `SD`, and no `AE`:

```python
study = tr.Theme().add_footnote({"AE": "adverse event", "SD": "standard deviation"})

report.theme(study)
```

- The short form must be a word of its own, with the same capital and small letters. `AEs` counts as `AE`.
- If the table explains the same short form itself, its own words are printed.
- The words in the page header and the page footer are not searched.
- In a figure, the title, the footnotes and the words in a matplotlib plot are searched. The words in a plotnine plot or in
  a picture file (PNG, JPEG) cannot be read, and there is no message. Give such a figure its own list:

```python
import matplotlib.pyplot as plt

figure, axes = plt.subplots(figsize=(5, 2))
axes.plot([1, 2, 3], [4.1, 4.6, 5.2])
figure.savefig("means.png")

tr.Report("means.png").title("Mean (SD) over time").add_footnote({"CI": "confidence interval"}).theme(study)
```

### A text for every empty cell

`.cells()` in a theme chooses cells with `when=`: `"missing"`, `"not missing"`, `"zero"`, or a statistic such as
`{"percent": ">=20"}`. A table without such cells stays as it is:

```python
import pandas as pd

visits = pd.DataFrame({"visit": ["Day 1", "Day 8"], "high": [142, None], "low": [88, 79]})
dashes = tr.Theme().cells(when="missing", text="-")

tr.Report(visits, row_labels="visit").theme(dashes)
```

Rows and columns belong to one table, so `rows=` and `columns=` stop in a theme.

### Dates as your study prints them

Every table with dates gets the format, and every other table stays as it is:

```python
study = tr.Theme().formats(dates="%d%b%Y")
starts = pd.DataFrame({"subject": ["101", "102"], "start": pd.to_datetime(["2027-01-02", "2027-01-15"])})

tr.Report(starts).theme(study)
```

[`formats()`](formats.md#dates-in-another-format) lists the formats.

### A theme without empty lines

The body of the table then has no empty line, in every table with this theme:

```python
bare = tr.Theme().blank_lines(visible=False)
visits = tr.data.vital_signs().query("visit in ['Baseline', 'Week 8']").head(8)
table = tr.Report(
    visits,
    row_labels="stat_label",
    row_groups=["param", "visit"],
    columns=["placebo", "drug_50"],
).column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})

table.theme(bare)
```

One table can switch the lines on again. Its own step wins over the theme:

```python
table.theme(bare).blank_lines(visible=True)
```

### What belongs to one table

```{.python .error}
tr.Theme().title("Table 1")
```

### When the computer does not have the font

```{.python .error}
tr.Theme().font("Ariel")
```
