{{signature}}

## See also

- [`Report.page_footer`](page_footer.md) does the same at the bottom.
- [Words in curly brackets](../guide/placeholders.md) lists all words that are filled in.

## Examples

```{.python .pages}
import tabreport as tr

demo = tr.data.demographics()
report = (
    tr.Report(demo, row_labels="stat_label", sections="variable")
    .title("Demographics")
    .column_headings({"placebo": "Placebo", "drug_50": "Drug 50"})
)

report.page_header(
    left=["Study ABC-123", "Final analysis"], right="Page {page} of {pages}"
)
```

### When a word is not known

```{.python .error}
report.page_header(right="Page {page} of {npages}")
```
