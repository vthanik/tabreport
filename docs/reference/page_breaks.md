{{signature}}

## See also

- [`Report.page`](page.md) sets the paper.
- [`Report`](report.md) starts a new page for each value of a column with `pages=`.
- [Where a page may end](../guide/pages.md#where-a-page-may-end) in the guide.

## Examples

### Keep row groups on one page

```{.python .pages}
import tabreport as tr

events = tr.data.adverse_events()
arms = {"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"}
report = tr.Report(
    events, row_labels="term", indent="indent_level", columns=list(arms)
).column_headers(arms)

report.page_breaks(keep_together=True)
```

A report without row groups and indents does not say which rows belong together. Name a column: its rows with the same
value stay on one page. Here it is the system organ class, which the table does not print:

```{.python .pages}
flat = tr.Report(events, row_labels="term", columns=list(arms)).column_headers(arms)

flat.page_breaks(keep_together="soc")
```

### Choose the columns of each page

The row labels are printed on both:

```python
tr.Report(events.head(9), row_labels="term", columns=list(arms)).column_headers(
    arms
).page_breaks(column_groups=[["placebo"], ["drug_50", "drug_100"]])
```

### Repeat a column

`repeat_columns=` names the columns that each page starts with. Here each page has the placebo group to compare with:

```python
wide = tr.Report(events.head(9), row_labels="term", columns=list(arms)).column_headers(
    arms
)

wide.page_breaks(
    column_groups=[["drug_50"], ["drug_100"]], repeat_columns=["term", "placebo"]
)
```

With `repeat_columns=[]` nothing is repeated, so the row labels stand on the first page only:

```python
wide.page_breaks(
    column_groups=[["term", "placebo"], ["drug_50", "drug_100"]], repeat_columns=[]
)
```

### When a column is forgotten

```{.python .error}
report.page_breaks(column_groups=[["placebo"], ["drug_50"]])._repr_html_()
```
