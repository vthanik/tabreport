{{signature}}

## See also

- [`Report.title`](title.md) sets the text above the table.
- [Titles and footnotes](../guide/notes.md) in the guide.

## Examples

### Add a plain line

```python
import tabreport as tr

demo = tr.data.demographics()
report = (
    tr.Report(demo, row_labels="stat_label", sections="variable")
    .title("Demographics")
    .column_headings({"placebo": "Placebo", "drug_50": "Drug 50"})
)

report.add_footnote("Source: the public CDISC pilot study.")
```

### Mark a column, a row or a cell

The marks are given in the order in which people read the table:

```python
(
    report.add_footnote("Both sexes together.", columns="Placebo")
    .add_footnote("At the first visit.", rows="Age (years)")
    .add_footnote("Standard deviation.", rows="Mean (SD)")
    .add_footnote("One value is estimated.", rows="Median", columns="Drug 50")
)
```

### Explain abbreviations

They stand in one line below the other footnotes, from A to Z:

```python
report.add_footnote(
    {"SD": "standard deviation", "Q1, Q3": "first and third quartile"}
)
```

### When the place does not exist

```{.python .error}
report.add_footnote("All groups together.", columns="placebos")._repr_html_()
```
