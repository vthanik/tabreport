{{signature}}

## See also

- [`Report.page_breaks`](page_breaks.md) says where a table goes on on the next page.
- [`Report.page_header`](page_header.md) and [`Report.page_footer`](page_footer.md) print lines in the margins.
- [Page layout](../guide/pages.md) in the guide.

## Examples

### Set the paper

```{.python .pages}
import tabreport as tr

demo = tr.data.demographics()
report = (
    tr.Report(demo, row_labels="stat_label", sections="variable")
    .title("Demographics")
    .column_headings({"placebo": "Placebo", "drug_50": "Drug 50"})
)

report.page(size="a4", orientation="portrait", margins=0.75, fontsize=8)
```

### Set the width of the table

`"100%"` is the width between the margins. `"89mm"` is one column of many journals:

```{.python .pages}
report.page(width="100%")
```

### Move a narrow table to the left

```{.python .pages}
report.page(align="left")
```

### When a value is not valid

```{.python .error}
report.page(size="legal")
```
