{{signature}}

## See also

- [`Report.page`](page.md) sets the paper.
- [`Report`](report.md) starts a new page for each value of a column with `pages=`.
- [Where a page may end](../guide/pages.md#where-a-page-may-end) in the guide.

## Examples

### Keep sections on one page

```{.python .pages}
import tabreport as tr

events = tr.data.adverse_events()
arms = {"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"}
report = tr.Report(events, row_labels="term", indent="indent_level").column_headings(arms)

report.page_breaks(keep_together=True)
```

### Choose the columns of each page

The row labels are printed on both:

```python
tr.Report(events.head(9), row_labels="term").column_headings(arms).page_breaks(
    column_groups=[["placebo"], ["drug_50", "drug_100"]]
)
```

### When a column is forgotten

```{.python .error}
report.page_breaks(column_groups=[["placebo"], ["drug_50"]])._repr_html_()
```
