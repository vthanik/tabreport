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
    tr.Report(
        demo,
        row_labels="stat_label",
        row_groups="variable",
        columns=["placebo", "drug_50"],
    )
    .title("Demographics")
    .column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})
)

report.page(size="a4", orientation="portrait", margins=0.75, fontsize=8)
```

`margins=` is in inches, one number for all sides. A list has the top, the right, the bottom and the left margin, as here
1 inch at the top and 0.5 inches elsewhere:

```{.python .pages}
report.page(margins=[1, 0.5, 0.5, 0.5])
```

### Set the width of the table

`"100%"` is the width between the margins:

```{.python .pages}
report.page(width="100%")
```

`"89mm"` is one column of many journals. Text breaks into more lines if it needs to:

```{.python .pages}
report.page(width="89mm")
```

### Move a narrow table to the left

```{.python .pages}
report.page(align="left")
```

### When a value is not valid

```{.python .error}
report.page(size="legal")
```
