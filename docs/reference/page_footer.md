{{signature}}

## See also

- [`Report.page_header`](page_header.md) does the same at the top.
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

report.page_footer(left="{program}", right="{datetime}", fontsize=8)
```
