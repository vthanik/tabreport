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

```python
report.column_headings(n={"Placebo": 86, "50 mg": 96, "100 mg": 72})
```

```python
report.column_headings(n={"Placebo": 86, "Active drug": 168}, n_text="N={n}")
```

### Change the look of one heading

```python
report.column_headings(columns="Active drug", color="navy", italic=True)
```

### When a heading has no number

```{.python .error}
report.column_headings(n={"Placebo": 86})._repr_html_()
```
